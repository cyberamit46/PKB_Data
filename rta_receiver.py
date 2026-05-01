#!/usr/bin/env python3
"""
RTA Historical Data Receiver - Module 1: Historical Data Fortress Load
Processes WBR4 (Investor Static Details) and WBR2 (Investor Transactions) from CAMS
"""

import os
import sys
import imaplib
import email
import hashlib
import tempfile
import shutil
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dotenv import load_dotenv

# Core dependencies
try:
    from supabase import create_client
    import pyzipper
    from dbfread import DBF
except ImportError as e:
    print(f"❌ Missing dependency: {e}")
    print("Please install: pip install supabase pyzipper dbfread python-dotenv")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class HistoricalDataReceiver:
    """Processes historical CAMS data from WBR4 and WBR2 emails"""
    
    def __init__(self):
        """Initialize the receiver with Supabase service role key"""
        # Load environment
        env_path = Path(__file__).parent / "Resources" / ".env"
        load_dotenv(dotenv_path=env_path)
        
        # Supabase configuration with service role key
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
        
        if not self.supabase_url or not self.supabase_service_key:
            raise ValueError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in .env")
        
        # Initialize Supabase client with service role key (bypasses RLS)
        self.supabase = create_client(self.supabase_url, self.supabase_service_key)
        logger.info("✅ Supabase client initialized with service role key")
        
        # Email configuration
        self.email_user = os.getenv('IMAP_EMAIL')
        self.email_password = os.getenv('IMAP_PASSWORD')
        self.imap_server = os.getenv('IMAP_HOST', 'imap.gmail.com')
        self.imap_port = int(os.getenv('IMAP_PORT', '993'))
        
        # ZIP password
        self.zip_password = os.getenv('CAMS_ZIP_PASSWORD')
        
        # Batch size for upserts
        self.batch_size = 500
        
    def connect_email(self) -> bool:
        """Connect to email server"""
        try:
            self.mail = imaplib.IMAP4_SSL(self.imap_server, self.imap_port)
            self.mail.login(self.email_user, self.email_password)
            logger.info("✅ Connected to email server")
            return True
        except Exception as e:
            logger.error(f"❌ Email connection failed: {e}")
            return False
    
    def find_historical_emails(self) -> List[Dict[str, Any]]:
        """Find historical WBR4 and WBR2 emails from CAMS"""
        historical_emails = []
        
        try:
            # Select inbox
            self.mail.select('inbox')
            
            # Search for all CAMS emails first, then filter by subject
            search_criteria = 'FROM "camsonline.com"'
            
            status, message_ids = self.mail.search(None, search_criteria)
            
            if status != 'OK':
                logger.error("❌ Search failed")
                return historical_emails
            
            email_ids = message_ids[0].split()
            logger.info(f"📧 Found {len(email_ids)} historical emails")
            
            # Filter emails for WBR4 and WBR2 subjects
            wbr_emails = []
            for email_id in email_ids:
                try:
                    # Fetch email
                    status, msg_data = self.mail.fetch(email_id, '(RFC822)')
                    
                    if status != 'OK':
                        continue
                    
                    # Parse email
                    raw_email = msg_data[0][1]
                    msg = email.message_from_bytes(raw_email)
                    
                    subject = msg.get('subject', '').upper()
                    
                    # Check for WBR4 or WBR2 in subject
                    if 'WBR4' in subject or 'WBR2' in subject or 'HISTORICAL' in subject:
                        wbr_emails.append(email_id)
                        
                except Exception as e:
                    logger.error(f"❌ Error checking email {email_id}: {e}")
                    continue
            
            logger.info(f"📧 Found {len(wbr_emails)} WBR4/WBR2 emails")
            
            # Process last 10 WBR emails
            for email_id in wbr_emails[-10:]:
                try:
                    # Fetch email
                    status, msg_data = self.mail.fetch(email_id, '(RFC822)')
                    
                    if status != 'OK':
                        continue
                    
                    # Parse email
                    raw_email = msg_data[0][1]
                    msg = email.message_from_bytes(raw_email)
                    
                    # Extract email details
                    email_data = {
                        'email_id': email_id.decode(),
                        'subject': msg.get('subject', ''),
                        'from': msg.get('from', ''),
                        'date': msg.get('date', ''),
                        'attachments': []
                    }
                    
                    # Extract attachments
                    for part in msg.walk():
                        if part.get_content_disposition() == 'attachment':
                            filename = part.get_filename()
                            if filename and filename.endswith('.zip'):
                                content = part.get_payload(decode=True)
                                email_data['attachments'].append({
                                    'filename': filename,
                                    'content': content
                                })
                    
                    if email_data['attachments']:
                        historical_emails.append(email_data)
                        logger.info(f"📎 Found email: {email_data['subject']} with {len(email_data['attachments'])} attachments")
                
                except Exception as e:
                    logger.error(f"❌ Error processing email {email_id}: {e}")
                    continue
        
        except Exception as e:
            logger.error(f"❌ Error finding historical emails: {e}")
        
        return historical_emails
    
    def decrypt_and_extract_zip(self, zip_content: bytes) -> List[Path]:
        """Decrypt ZIP file and extract DBF files"""
        extracted_files = []
        
        try:
            # Create temporary directory
            temp_dir = Path(tempfile.mkdtemp(prefix='cams_historical_'))
            
            # Write ZIP content to temporary file
            zip_path = temp_dir / 'historical.zip'
            with open(zip_path, 'wb') as f:
                f.write(zip_content)
            
            # Extract with password
            with pyzipper.AESZipFile(zip_path) as zip_file:
                zip_file.extractall(temp_dir, pwd=self.zip_password.encode())
            
            # Find DBF files
            for file_path in temp_dir.glob('*.dbf'):
                extracted_files.append(file_path)
                logger.info(f"📄 Extracted DBF: {file_path.name}")
            
            # Store temp directory for cleanup
            self.temp_dir = temp_dir
            
        except Exception as e:
            logger.error(f"❌ Error extracting ZIP: {e}")
        
        return extracted_files
    
    def parse_dbf_file(self, dbf_path: Path) -> List[Dict[str, Any]]:
        """Parse DBF file and return records"""
        try:
            table = DBF(str(dbf_path), load=True)
            records = list(table)
            logger.info(f"📊 Parsed {len(records)} records from {dbf_path.name}")
            return records
        except Exception as e:
            logger.error(f"❌ Error parsing DBF {dbf_path.name}: {e}")
            return []
    
    def process_wbr4_data(self, records: List[Dict[str, Any]]) -> Tuple[List[Dict], List[Dict]]:
        """Process WBR4 (Investor Static Details) data"""
        investors = []
        folios = []
        
        for record in records:
            try:
                # Extract investor data
                pan = str(record.get('PAN', '')).strip()
                investor_name = str(record.get('INV_NAME', '')).strip()
                email = str(record.get('EMAIL', '')).strip()
                phone = str(record.get('PHONE_RES', '')).strip()
                address = f"{record.get('ADDRESS1', '')} {record.get('ADDRESS2', '')} {record.get('ADDRESS3', '')}".strip()
                city = str(record.get('CITY', '')).strip()
                pincode = str(record.get('PINCODE', '')).strip()
                
                if pan and investor_name:
                    investor = {
                        'pan': pan,
                        'name': investor_name,
                        'email': email if email else None,
                        'phone': phone if phone else None,
                        'address': address if address else None,
                        'city': city if city else None,
                        'pincode': pincode if pincode else None,
                        'updated_at': datetime.now().isoformat()
                    }
                    investors.append(investor)
                
                # Extract folio data
                folio_number = str(record.get('FOLIOCHK', '')).strip()
                if folio_number and pan:
                    folio = {
                        'folio_number': folio_number,
                        'pan': pan,
                        'scheme_name': str(record.get('SCH_NAME', '')).strip(),
                        'amc_code': str(record.get('AMC_CODE', '')).strip(),
                        'created_at': datetime.now().isoformat(),
                        'updated_at': datetime.now().isoformat()
                    }
                    folios.append(folio)
            
            except Exception as e:
                logger.error(f"❌ Error processing WBR4 record: {e}")
                continue
        
        logger.info(f"👥 Processed {len(investors)} investors and {len(folios)} folios")
        return investors, folios
    
    def process_wbr2_data(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process WBR2 (Investor Transactions) data"""
        transactions = []
        
        for record in records:
            try:
                # Extract transaction data
                rta_ref_number = str(record.get('RTA_REF_NO', '')).strip()
                folio = str(record.get('FOLIO_NO', '')).strip()
                transaction_date = str(record.get('TRXN_DATE', '')).strip()
                amount = float(record.get('AMOUNT', 0)) if record.get('AMOUNT') else 0.0
                units = float(record.get('UNITS', 0)) if record.get('UNITS') else 0.0
                nav = float(record.get('NAV', 0)) if record.get('NAV') else 0.0
                transaction_type = str(record.get('TRXN_TYPE', '')).strip()
                scheme_name = str(record.get('SCHEME', '')).strip()
                
                # Generate idempotency hash
                hash_data = f"{rta_ref_number}{folio}{transaction_date}{amount}"
                transaction_hash = hashlib.sha256(hash_data.encode('utf-8')).hexdigest()
                
                if folio and transaction_date:
                    transaction = {
                        'transaction_hash': transaction_hash,
                        'rta_ref_number': rta_ref_number if rta_ref_number else None,
                        'folio': folio,
                        'transaction_date': transaction_date,
                        'transaction_type': transaction_type if transaction_type else None,
                        'amount': amount,
                        'units': units,
                        'nav': nav,
                        'scheme_name': scheme_name if scheme_name else None,
                        'transaction_desc': f"{transaction_type} - {scheme_name}" if transaction_type and scheme_name else None,
                        'balance_units': 0.0,  # Will be updated later
                        'created_at': datetime.now().isoformat()
                    }
                    transactions.append(transaction)
            
            except Exception as e:
                logger.error(f"❌ Error processing WBR2 record: {e}")
                continue
        
        logger.info(f"💳 Processed {len(transactions)} transactions")
        return transactions
    
    def batch_upsert(self, table_name: str, data: List[Dict[str, Any]], conflict_column: str = None) -> int:
        """Batch upsert data to Supabase"""
        if not data:
            return 0
        
        total_upserted = 0
        total_batches = (len(data) + self.batch_size - 1) // self.batch_size
        
        for i in range(0, len(data), self.batch_size):
            batch = data[i:i + self.batch_size]
            batch_num = (i // self.batch_size) + 1
            
            try:
                if conflict_column:
                    response = self.supabase.table(table_name).upsert(
                        batch, 
                        on_conflict=conflict_column
                    ).execute()
                else:
                    response = self.supabase.table(table_name).upsert(batch).execute()
                
                if response.data:
                    batch_upserted = len(response.data)
                    total_upserted += batch_upserted
                    logger.info(f"✅ Batch {batch_num}/{total_batches}: Upserted {batch_upserted} records to {table_name}")
                else:
                    logger.warning(f"⚠️ Batch {batch_num}/{total_batches}: No data returned from {table_name}")
            
            except Exception as e:
                logger.error(f"❌ Batch {batch_num}/{total_batches} failed for {table_name}: {e}")
                continue
        
        return total_upserted
    
    def cleanup_temp_files(self):
        """Clean up temporary files"""
        try:
            if hasattr(self, 'temp_dir') and self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
                logger.info("🧹 Cleaned up temporary files")
        except Exception as e:
            logger.error(f"❌ Error cleaning up temp files: {e}")
    
    def run_historical_load(self):
        """Run the complete historical data load process"""
        logger.info("🚀 Starting Historical Data Fortress Load")
        
        try:
            # Connect to email
            if not self.connect_email():
                return
            
            # Find historical emails
            historical_emails = self.find_historical_emails()
            
            if not historical_emails:
                logger.warning("⚠️ No historical emails found")
                return
            
            total_investors = []
            total_folios = []
            total_transactions = []
            
            # Process each email
            for email_data in historical_emails:
                logger.info(f"📧 Processing email: {email_data['subject']}")
                
                for attachment in email_data['attachments']:
                    logger.info(f"📎 Processing attachment: {attachment['filename']}")
                    
                    # Extract DBF files
                    dbf_files = self.decrypt_and_extract_zip(attachment['content'])
                    
                    for dbf_path in dbf_files:
                        logger.info(f"📄 Parsing DBF file: {dbf_path.name}")
                        
                        # Parse DBF records
                        records = self.parse_dbf_file(dbf_path)
                        
                        if not records:
                            continue
                        
                        # Print first record for debugging
                        logger.info("🔍 First record structure:")
                        for key, value in list(records[0].items())[:5]:
                            logger.info(f"  {key}: {value}")
                        
                        # Determine file type and process
                        filename = dbf_path.name.upper()
                        
                        if 'WBR4' in filename or 'INVESTOR' in filename:
                            # Process WBR4 (Investor Static Details)
                            investors, folios = self.process_wbr4_data(records)
                            total_investors.extend(investors)
                            total_folios.extend(folios)
                            
                        elif 'WBR2' in filename or 'TRANSACTION' in filename:
                            # Process WBR2 (Investor Transactions)
                            transactions = self.process_wbr2_data(records)
                            total_transactions.extend(transactions)
                        
                        else:
                            logger.warning(f"⚠️ Unknown file type: {filename}")
            
            # Batch upsert all data
            logger.info("💾 Starting batch upsert to Supabase")
            
            # Upsert investors
            if total_investors:
                logger.info(f"👥 Upserting {len(total_investors)} investors...")
                investor_count = self.batch_upsert('investor_profiles', total_investors, 'pan')
                logger.info(f"✅ Investors upserted: {investor_count}")
            
            # Upsert folios
            if total_folios:
                logger.info(f"📋 Upserting {len(total_folios)} folios...")
                folio_count = self.batch_upsert('folios', total_folios, 'folio_number')
                logger.info(f"✅ Folios upserted: {folio_count}")
            
            # Upsert transactions
            if total_transactions:
                logger.info(f"💳 Upserting {len(total_transactions)} transactions...")
                transaction_count = self.batch_upsert('portfolio_transactions', total_transactions, 'transaction_hash')
                logger.info(f"✅ Transactions upserted: {transaction_count}")
            
            logger.info("🎉 Historical Data Fortress Load completed successfully!")
            
        except KeyError as e:
            logger.error(f"❌ KeyError: {e}")
            logger.error("🔍 This suggests DBF headers don't match our assumptions")
            if 'records' in locals() and records:
                logger.error("📋 First raw DBF record:")
                for key, value in records[0].items():
                    logger.error(f"  {key}: {value}")
            logger.error("❌ Please review the DBF structure and provide correct field mapping")
            
        except Exception as e:
            logger.error(f"❌ Unexpected error: {e}")
            import traceback
            traceback.print_exc()
        
        finally:
            # Cleanup
            self.cleanup_temp_files()
            if hasattr(self, 'mail'):
                self.mail.logout()
                logger.info("📧 Logged out from email server")

def main():
    """Main execution function"""
    try:
        receiver = HistoricalDataReceiver()
        receiver.run_historical_load()
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

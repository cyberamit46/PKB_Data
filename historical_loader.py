#!/usr/bin/env python3
"""
Historical Data Loader - Module 1: WBR1 & WBR2A Processing
Processes WBR1 (Historical NAVs) and WBR2A (Historical Transactions) from CAMS
"""

import os
import sys
import imaplib
import email
import hashlib
import tempfile
import shutil
import logging
from datetime import datetime, date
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

class HistoricalDataLoader:
    """Processes historical WBR1 and WBR2A data from CAMS"""
    
    def __init__(self):
        """Initialize the loader with Supabase service role key"""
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
        
        # Batch sizes
        self.transaction_batch_size = 500
        self.nav_batch_size = 1000
        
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
        """Find WBR1 and WBR2A emails from CAMS"""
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
            logger.info(f"📧 Found {len(email_ids)} CAMS emails")
            
            # Filter emails for WBR1 and WBR2A subjects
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
                    
                    # Check for WBR1 or WBR2A in subject
                    if 'WBR1' in subject or 'WBR2A' in subject:
                        wbr_emails.append(email_id)
                        
                except Exception as e:
                    logger.error(f"❌ Error checking email {email_id}: {e}")
                    continue
            
            logger.info(f"📧 Found {len(wbr_emails)} WBR1/WBR2A emails")
            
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
    
    def process_wbr2a_data(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process WBR2A (Historical Transactions) data"""
        transactions = []
        
        # SAFETY CHECK: Print first record structure
        logger.info("🔍 SAFETY CHECK - WBR2A First Record Structure:")
        if records:
            first_record = records[0]
            for key, value in list(first_record.items())[:10]:
                logger.info(f"  {key}: {value}")
            logger.info(f"  Total fields: {len(first_record)}")
        
        # Ask user to confirm mapping if needed
        expected_fields = ['FOLIO_NO', 'TRXN_DATE', 'AMOUNT', 'UNITS', 'NAV', 'TRXN_TYPE', 'SCHEME', 'RTA_REF_NO']
        if records:
            available_fields = list(records[0].keys())
            missing_fields = [field for field in expected_fields if field not in available_fields]
            
            if missing_fields:
                logger.error(f"❌ MISSING EXPECTED FIELDS: {missing_fields}")
                logger.error(f"🔍 AVAILABLE FIELDS: {available_fields}")
                logger.error("❌ STOPPING - Please clarify the field mapping before proceeding")
                return []
        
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
                
                # Generate idempotency hash (CRITICAL: Same as standard transactions)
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
                logger.error(f"❌ Error processing WBR2A record: {e}")
                continue
        
        logger.info(f"💳 Processed {len(transactions)} WBR2A transactions")
        return transactions
    
    def process_wbr1_data(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process WBR1 (Historical NAVs) data"""
        nav_records = []
        
        # SAFETY CHECK: Print first record structure
        logger.info("🔍 SAFETY CHECK - WBR1 First Record Structure:")
        if records:
            first_record = records[0]
            for key, value in list(first_record.items())[:10]:
                logger.info(f"  {key}: {value}")
            logger.info(f"  Total fields: {len(first_record)}")
        
        # Ask user to confirm mapping if needed
        expected_fields = ['SCHEME', 'ISIN', 'NAV', 'NAV_DATE', 'SCHEME_CODE']
        if records:
            available_fields = list(records[0].keys())
            missing_fields = [field for field in expected_fields if field not in available_fields]
            
            if missing_fields:
                logger.error(f"❌ MISSING EXPECTED FIELDS: {missing_fields}")
                logger.error(f"🔍 AVAILABLE FIELDS: {available_fields}")
                logger.error("❌ STOPPING - Please clarify the field mapping before proceeding")
                return []
        
        for record in records:
            try:
                # Extract NAV data
                scheme_code = str(record.get('SCHEME_CODE', '')).strip()
                isin = str(record.get('ISIN', '')).strip()
                nav_date = str(record.get('NAV_DATE', '')).strip()
                nav_price = float(record.get('NAV', 0)) if record.get('NAV') else 0.0
                
                # Handle date formatting
                if nav_date:
                    try:
                        # Try to parse date (DBF dates might be in different formats)
                        if isinstance(nav_date, datetime):
                            nav_date = nav_date.strftime('%Y-%m-%d')
                        elif len(nav_date) == 8:  # YYYYMMDD format
                            nav_date = f"{nav_date[:4]}-{nav_date[4:6]}-{nav_date[6:8]}"
                        # Add other date format handling as needed
                    except:
                        logger.warning(f"⚠️ Could not parse date: {nav_date}")
                        continue
                
                if scheme_code and nav_date and nav_price > 0:
                    nav_record = {
                        'scheme_code': scheme_code,
                        'isin': isin if isin else None,
                        'nav_date': nav_date,
                        'nav_price': nav_price
                    }
                    nav_records.append(nav_record)
            
            except Exception as e:
                logger.error(f"❌ Error processing WBR1 record: {e}")
                continue
        
        logger.info(f"💰 Processed {len(nav_records)} WBR1 NAV records")
        return nav_records
    
    def batch_upsert_transactions(self, transactions: List[Dict[str, Any]]) -> int:
        """Batch upsert transactions to Supabase"""
        if not transactions:
            return 0
        
        total_upserted = 0
        total_batches = (len(transactions) + self.transaction_batch_size - 1) // self.transaction_batch_size
        
        for i in range(0, len(transactions), self.transaction_batch_size):
            batch = transactions[i:i + self.transaction_batch_size]
            batch_num = (i // self.transaction_batch_size) + 1
            
            try:
                response = self.supabase.table('portfolio_transactions').upsert(
                    batch, 
                    on_conflict='transaction_hash'
                ).execute()
                
                if response.data:
                    batch_upserted = len(response.data)
                    total_upserted += batch_upserted
                    logger.info(f"✅ WBR2A Batch {batch_num}/{total_batches}: Upserted {batch_upserted} transactions")
                else:
                    logger.warning(f"⚠️ WBR2A Batch {batch_num}/{total_batches}: No data returned")
            
            except Exception as e:
                logger.error(f"❌ WBR2A Batch {batch_num}/{total_batches} failed: {e}")
                continue
        
        return total_upserted
    
    def batch_upsert_navs(self, nav_records: List[Dict[str, Any]]) -> int:
        """Batch upsert NAV records to Supabase"""
        if not nav_records:
            return 0
        
        total_upserted = 0
        total_batches = (len(nav_records) + self.nav_batch_size - 1) // self.nav_batch_size
        
        for i in range(0, len(nav_records), self.nav_batch_size):
            batch = nav_records[i:i + self.nav_batch_size]
            batch_num = (i // self.nav_batch_size) + 1
            
            try:
                response = self.supabase.table('historical_navs').upsert(
                    batch, 
                    on_conflict='scheme_code,nav_date'
                ).execute()
                
                if response.data:
                    batch_upserted = len(response.data)
                    total_upserted += batch_upserted
                    logger.info(f"✅ WBR1 Batch {batch_num}/{total_batches}: Upserted {batch_upserted}/{len(nav_records)} NAV records")
                else:
                    logger.warning(f"⚠️ WBR1 Batch {batch_num}/{total_batches}: No data returned")
            
            except Exception as e:
                logger.error(f"❌ WBR1 Batch {batch_num}/{total_batches} failed: {e}")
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
        logger.info("🚀 Starting Historical WBR1 & WBR2A Data Load")
        
        try:
            # Verify historical_navs table exists
            try:
                test_response = self.supabase.table('historical_navs').select('*').limit(1).execute()
                logger.info("✅ historical_navs table exists and is accessible")
            except Exception as e:
                logger.error(f"❌ historical_navs table not accessible: {e}")
                logger.error("🔧 Please create the table first using the SQL provided")
                return
            
            # Connect to email
            if not self.connect_email():
                return
            
            # Find historical emails
            historical_emails = self.find_historical_emails()
            
            if not historical_emails:
                logger.warning("⚠️ No WBR1/WBR2A emails found")
                return
            
            total_transactions = []
            total_navs = []
            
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
                        
                        # Determine file type and process
                        filename = dbf_path.name.upper()
                        
                        if 'WBR2A' in filename or 'TRANSACTION' in filename:
                            # Process WBR2A (Historical Transactions)
                            transactions = self.process_wbr2a_data(records)
                            if transactions:  # Only proceed if safety check passed
                                total_transactions.extend(transactions)
                            
                        elif 'WBR1' in filename or 'NAV' in filename:
                            # Process WBR1 (Historical NAVs)
                            navs = self.process_wbr1_data(records)
                            if navs:  # Only proceed if safety check passed
                                total_navs.extend(navs)
                        
                        else:
                            logger.warning(f"⚠️ Unknown file type: {filename}")
            
            # Batch upsert all data
            logger.info("💾 Starting batch upsert to Supabase")
            
            # Upsert WBR2A transactions
            if total_transactions:
                logger.info(f"💳 Upserting {len(total_transactions)} WBR2A transactions...")
                transaction_count = self.batch_upsert_transactions(total_transactions)
                logger.info(f"✅ WBR2A Transactions upserted: {transaction_count}")
            
            # Upsert WBR1 NAVs
            if total_navs:
                logger.info(f"💰 Upserting {len(total_navs)} WBR1 NAV records...")
                nav_count = self.batch_upsert_navs(total_navs)
                logger.info(f"✅ WBR1 NAVs upserted: {nav_count}")
            
            logger.info("🎉 Historical WBR1 & WBR2A Data Load completed successfully!")
            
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
        loader = HistoricalDataLoader()
        loader.run_historical_load()
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

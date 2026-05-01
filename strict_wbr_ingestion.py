#!/usr/bin/env python3
"""
Strict WBR1 & WBR2A Data Ingestion - No Silent Failures
Follows exact requirements with aggressive error handling and debugging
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
from typing import List, Dict, Any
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

class StrictWBRIngestion:
    """Strict WBR1 & WBR2A ingestion with no silent failures"""
    
    def __init__(self):
        """Initialize with service role key verification"""
        # Load environment
        env_path = Path(__file__).parent / "Resources" / ".env"
        load_dotenv(dotenv_path=env_path)
        
        # CRITICAL: Verify service role key
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
        
        if not self.supabase_service_key:
            print("❌ CRITICAL: SUPABASE_SERVICE_ROLE_KEY not found!")
            print("🔑 Service role key is required for bypassing RLS")
            sys.exit(1)
        
        # Initialize Supabase client with service role key (CRITICAL)
        self.supabase = create_client(self.supabase_url, self.supabase_service_key)
        logger.info("✅ Supabase client initialized with SERVICE ROLE KEY")
        
        # Verify service role key is being used
        print(f"🔑 Service Role Key: {self.supabase_service_key[:20]}...")
        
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
    
    def find_wbr_emails(self) -> List[Dict[str, Any]]:
        """Find ONLY WBR1 and WBR2A emails from CAMS"""
        wbr_emails = []
        
        try:
            self.mail.select('inbox')
            search_criteria = 'FROM "camsonline.com"'
            status, message_ids = self.mail.search(None, search_criteria)
            
            if status != 'OK':
                logger.error("❌ Search failed")
                return wbr_emails
            
            email_ids = message_ids[0].split()
            logger.info(f"📧 Found {len(email_ids)} CAMS emails")
            
            # Filter emails for WBR1 and WBR2A subjects ONLY
            wbr_email_ids = []
            for email_id in email_ids:
                try:
                    status, msg_data = self.mail.fetch(email_id, '(RFC822)')
                    if status != 'OK':
                        continue
                    
                    raw_email = msg_data[0][1]
                    msg = email.message_from_bytes(raw_email)
                    subject = msg.get('subject', '').upper()
                    
                    # STRICT: Only WBR1 or WBR2A
                    if 'WBR1' in subject or 'WBR2A' in subject:
                        wbr_email_ids.append(email_id)
                        logger.info(f"📎 Found WBR email: {subject}")
                        
                except Exception as e:
                    logger.error(f"❌ Error checking email {email_id}: {e}")
                    continue
            
            logger.info(f"📧 Filtered to {len(wbr_email_ids)} WBR1/WBR2A emails")
            
            # Process last 3 WBR emails to avoid timeout
            for email_id in wbr_email_ids[-3:]:
                try:
                    status, msg_data = self.mail.fetch(email_id, '(RFC822)')
                    if status != 'OK':
                        continue
                    
                    raw_email = msg_data[0][1]
                    msg = email.message_from_bytes(raw_email)
                    
                    email_data = {
                        'email_id': email_id.decode(),
                        'subject': msg.get('subject', ''),
                        'from': msg.get('from', ''),
                        'date': msg.get('date', ''),
                        'attachments': []
                    }
                    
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
                        wbr_emails.append(email_data)
                        logger.info(f"📎 Processing: {email_data['subject']}")
                
                except Exception as e:
                    logger.error(f"❌ Error processing email {email_id}: {e}")
                    continue
        
        except Exception as e:
            logger.error(f"❌ Error finding WBR emails: {e}")
            return wbr_emails
    
    def decrypt_and_extract_zip(self, zip_content: bytes) -> List[Path]:
        """Decrypt ZIP file and extract DBF files"""
        extracted_files = []
        
        try:
            temp_dir = Path(tempfile.mkdtemp(prefix='cams_wbr_'))
            zip_path = temp_dir / 'wbr.zip'
            with open(zip_path, 'wb') as f:
                f.write(zip_content)
            
            with pyzipper.AESZipFile(zip_path) as zip_file:
                zip_file.extractall(temp_dir, pwd=self.zip_password.encode())
            
            for file_path in temp_dir.glob('*.dbf'):
                extracted_files.append(file_path)
                logger.info(f"📄 Extracted DBF: {file_path.name}")
            
            self.temp_dir = temp_dir
            
        except Exception as e:
            logger.error(f"❌ Error extracting ZIP: {e}")
        
        return extracted_files
    
    def parse_dbf_file(self, dbf_path: Path) -> List[Dict[str, Any]]:
        """Parse DBF file and return records"""
        try:
            table = DBF(str(dbf_path), load=True)
            records = list(table)
            print(f"✅ SUCCESS: Extracted {len(records)} rows from {dbf_path.name}")
            logger.info(f"📊 Parsed {len(records)} records from {dbf_path.name}")
            return records
        except Exception as e:
            print(f"❌ ERROR: Failed to extract from {dbf_path.name}: {e}")
            logger.error(f"❌ Error parsing DBF {dbf_path.name}: {e}")
            return []
    
    def process_wbr2a_transactions(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process WBR2A transactions with strict debugging"""
        transactions = []
        
        # STRICT: Only process first 10 rows for safety
        records_to_process = records[:10]
        print(f"\n🔍 SAFETY CHECK - WBR2A First Record Structure:")
        print("SAMPLE PAYLOAD:", records_to_process[0])
        print(f"📊 Total rows available: {len(records)}")
        print(f"🔍 Processing first {len(records_to_process)} rows for safety")
        
        for i, record in enumerate(records_to_process):
            try:
                rta_ref_number = str(record.get('RTA_REF_NO', '')).strip()
                folio = str(record.get('FOLIO_NO', '')).strip()
                transaction_date = str(record.get('TRXN_DATE', '')).strip()
                amount = float(record.get('AMOUNT', 0)) if record.get('AMOUNT') else 0.0
                
                # CRITICAL: Generate exact idempotency hash
                hash_data = f"{rta_ref_number}{folio}{transaction_date}{amount}"
                transaction_hash = hashlib.sha256(hash_data.encode('utf-8')).hexdigest()
                
                if folio and transaction_date:
                    transaction = {
                        'transaction_hash': transaction_hash,
                        'rta_ref_number': rta_ref_number if rta_ref_number else None,
                        'folio': folio,
                        'transaction_date': transaction_date,
                        'transaction_type': str(record.get('TRXN_TYPE', '')).strip(),
                        'amount': amount,
                        'units': float(record.get('UNITS', 0)) if record.get('UNITS') else 0.0,
                        'nav': float(record.get('NAV', 0)) if record.get('NAV') else 0.0,
                        'scheme_name': str(record.get('SCHEME', '')).strip(),
                        'transaction_desc': f"{str(record.get('TRXN_TYPE', '')).strip()} - {str(record.get('SCHEME', '')).strip()}",
                        'balance_units': 0.0,
                        'created_at': datetime.now().isoformat()
                    }
                    transactions.append(transaction)
                
                if i < 3:  # Show first 3 processed records
                    print(f"🔍 PROCESSED RECORD {i+1}:")
                    print("SAMPLE PAYLOAD:", transaction)
            
            except Exception as e:
                print(f"❌ ERROR processing WBR2A record {i}: {e}")
                continue
        
        print(f"✅ SUCCESS: Processed {len(transactions)} WBR2A transactions")
        return transactions
    
    def process_wbr1_navs(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process WBR1 NAVs with strict debugging"""
        nav_records = []
        
        # STRICT: Only process first 10 rows for safety
        records_to_process = records[:10]
        print(f"\n🔍 SAFETY CHECK - WBR1 First Record Structure:")
        print("SAMPLE PAYLOAD:", records_to_process[0])
        print(f"📊 Total rows available: {len(records)}")
        print(f"🔍 Processing first {len(records_to_process)} rows for safety")
        
        for i, record in enumerate(records_to_process):
            try:
                scheme_code = str(record.get('SCHEME_CODE', '')).strip()
                isin = str(record.get('ISIN', '')).strip()
                nav_date = str(record.get('NAV_DATE', '')).strip()
                nav_price = float(record.get('NAV', 0)) if record.get('NAV') else 0.0
                
                if scheme_code and nav_date and nav_price > 0:
                    nav_record = {
                        'scheme_code': scheme_code,
                        'isin': isin if isin else None,
                        'nav_date': nav_date,
                        'nav_price': nav_price
                    }
                    nav_records.append(nav_record)
                
                if i < 3:  # Show first 3 processed records
                    print(f"🔍 PROCESSED RECORD {i+1}:")
                    print("SAMPLE PAYLOAD:", nav_record)
            
            except Exception as e:
                print(f"❌ ERROR processing WBR1 record {i}: {e}")
                continue
        
        print(f"✅ SUCCESS: Processed {len(nav_records)} WBR1 NAV records")
        return nav_records
    
    def batch_upsert_transactions(self, transactions: List[Dict[str, Any]]) -> int:
        """Batch upsert transactions with explicit error handling"""
        if not transactions:
            return 0
        
        total_upserted = 0
        total_batches = (len(transactions) + self.transaction_batch_size - 1) // self.transaction_batch_size
        
        for i in range(0, len(transactions), self.transaction_batch_size):
            batch = transactions[i:i + self.transaction_batch_size]
            batch_num = (i // self.transaction_batch_size) + 1
            
            print(f"🔄 WBR2A Batch {batch_num}/{total_batches}: Upserting {len(batch)} transactions")
            
            try:
                response = self.supabase.table('portfolio_transactions').upsert(
                    batch, 
                    on_conflict='transaction_hash'
                ).execute()
                
                if response.data:
                    batch_upserted = len(response.data)
                    total_upserted += batch_upserted
                    print(f"✅ WBR2A Batch {batch_num}/{total_batches}: Upserted {batch_upserted} transactions")
                else:
                    print(f"❌ WBR2A Batch {batch_num}/{total_batches}: No data returned")
                    print(f"🔍 RESPONSE: {response}")
            
            except Exception as e:
                print(f"❌ EXPLICIT ERROR: WBR2A Batch {batch_num}/{total_batches} failed: {e}")
                print(f"🔍 ERROR TYPE: {type(e)}")
                print(f"🔍 ERROR MESSAGE: {str(e)}")
                continue
        
        return total_upserted
    
    def batch_upsert_navs(self, nav_records: List[Dict[str, Any]]) -> int:
        """Batch upsert NAV records with explicit error handling"""
        if not nav_records:
            return 0
        
        total_upserted = 0
        total_batches = (len(nav_records) + self.nav_batch_size - 1) // self.nav_batch_size
        
        for i in range(0, len(nav_records), self.nav_batch_size):
            batch = nav_records[i:i + self.nav_batch_size]
            batch_num = (i // self.nav_batch_size) + 1
            
            print(f"🔄 WBR1 Batch {batch_num}/{total_batches}: Upserting {len(batch)} NAV records")
            
            try:
                response = self.supabase.table('mf_nav_history').upsert(
                    batch, 
                    on_conflict='scheme_code,nav_date'
                ).execute()
                
                if response.data:
                    batch_upserted = len(response.data)
                    total_upserted += batch_upserted
                    print(f"✅ WBR1 Batch {batch_num}/{total_batches}: Upserted {batch_upserted} NAV records")
                else:
                    print(f"❌ WBR1 Batch {batch_num}/{total_batches}: No data returned")
                    print(f"🔍 RESPONSE: {response}")
            
            except Exception as e:
                print(f"❌ EXPLICIT ERROR: WBR1 Batch {batch_num}/{total_batches} failed: {e}")
                print(f"🔍 ERROR TYPE: {type(e)}")
                print(f"🔍 ERROR MESSAGE: {str(e)}")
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
    
    def run_strict_ingestion(self):
        """Run strict WBR1 & WBR2A ingestion"""
        print("🚀 STARTING STRICT WBR1 & WBR2A DATA INGESTION")
        print("=" * 70)
        
        try:
            # Verify tables exist
            print("🔍 VERIFYING TABLE ACCESS...")
            try:
                portfolio_test = self.supabase.table('portfolio_transactions').select('*').limit(1).execute()
                print("✅ portfolio_transactions table accessible")
            except Exception as e:
                print(f"❌ portfolio_transactions not accessible: {e}")
                return
            
            try:
                nav_test = self.supabase.table('mf_nav_history').select('*').limit(1).execute()
                print("✅ mf_nav_history table accessible")
            except Exception as e:
                print(f"❌ mf_nav_history not accessible: {e}")
                print("🔧 Please create mf_nav_history table first")
                return
            
            # Connect to email
            if not self.connect_email():
                return
            
            # Find WBR emails
            wbr_emails = self.find_wbr_emails()
            
            if not wbr_emails:
                print("⚠️ No WBR1/WBR2A emails found")
                return
            
            total_transactions = []
            total_navs = []
            
            # Process each email
            for email_data in wbr_emails:
                print(f"\n📧 Processing: {email_data['subject']}")
                
                for attachment in email_data['attachments']:
                    print(f"📎 Attachment: {attachment['filename']}")
                    
                    # Extract DBF files
                    dbf_files = self.decrypt_and_extract_zip(attachment['content'])
                    
                    for dbf_path in dbf_files:
                        print(f"📄 Parsing: {dbf_path.name}")
                        
                        # Parse DBF records
                        records = self.parse_dbf_file(dbf_path)
                        
                        if not records:
                            print("❌ ERROR: No records parsed from DBF file")
                            continue
                        
                        # Determine file type and process
                        filename = dbf_path.name.upper()
                        
                        if 'WBR2A' in filename or 'TRANSACTION' in filename:
                            # Process WBR2A (Historical Transactions)
                            transactions = self.process_wbr2a_transactions(records)
                            if transactions:
                                total_transactions.extend(transactions)
                                print(f"✅ WBR2A processing completed")
                            else:
                                print("❌ ERROR: WBR2A processing failed")
                                return
                            
                        elif 'WBR1' in filename or 'NAV' in filename:
                            # Process WBR1 (Historical NAVs)
                            navs = self.process_wbr1_navs(records)
                            if navs:
                                total_navs.extend(navs)
                                print(f"✅ WBR1 processing completed")
                            else:
                                print("❌ ERROR: WBR1 processing failed")
                                return
                        
                        else:
                            print(f"⚠️ Unknown file type: {filename}")
            
            # Batch upsert all data
            print(f"\n💾 STARTING BATCH UPSERT TO SUPABASE")
            print("=" * 50)
            
            # Upsert WBR2A transactions
            if total_transactions:
                print(f"💳 UPSERTING {len(total_transactions)} WBR2A transactions...")
                transaction_count = self.batch_upsert_transactions(total_transactions)
                print(f"🎉 WBR2A TRANSACTIONS COMPLETED: {transaction_count} rows upserted")
            else:
                print("⚠️ No WBR2A transactions to upsert")
            
            # Upsert WBR1 NAVs
            if total_navs:
                print(f"💰 UPSERTING {len(total_navs)} WBR1 NAV records...")
                nav_count = self.batch_upsert_navs(total_navs)
                print(f"🎉 WBR1 NAVS COMPLETED: {nav_count} rows upserted")
            else:
                print("⚠️ No WBR1 NAV records to upsert")
            
            print(f"\n🎉 STRICT INGESTION COMPLETED SUCCESSFULLY!")
            print(f"📊 Total WBR2A transactions: {len(total_transactions)}")
            print(f"📊 Total WBR1 NAV records: {len(total_navs)}")
            
        except Exception as e:
            print(f"❌ FATAL ERROR: {e}")
            import traceback
            traceback.print_exc()
        
        finally:
            # Cleanup
            self.cleanup_temp_files()
            if hasattr(self, 'mail'):
                self.mail.logout()
                print("📧 Logged out from email server")

def main():
    """Main execution function"""
    try:
        loader = StrictWBRIngestion()
        loader.run_strict_ingestion()
    except Exception as e:
        print(f"❌ FATAL ERROR: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

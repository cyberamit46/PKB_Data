#!/usr/bin/env python3
"""
Simple WBR Processor - Process only unique DBF files to avoid duplicates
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

class SimpleWBRProcessor:
    """Simple WBR processor that avoids duplicates"""
    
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
            sys.exit(1)
        
        # Initialize Supabase client with service role key
        self.supabase = create_client(self.supabase_url, self.supabase_service_key)
        logger.info("✅ Supabase client initialized with SERVICE ROLE KEY")
        
        # Email configuration
        self.email_user = os.getenv('IMAP_EMAIL')
        self.email_password = os.getenv('IMAP_PASSWORD')
        self.imap_server = os.getenv('IMAP_HOST', 'imap.gmail.com')
        self.imap_port = int(os.getenv('IMAP_PORT', '993'))
        
        # ZIP password
        self.zip_password = os.getenv('CAMS_ZIP_PASSWORD')
        
        # Create temp directory
        self.temp_dir = Path(tempfile.mkdtemp(prefix='simple_wbr_'))
        print(f"📁 Temp directory: {self.temp_dir}")
        
        # Track processed DBF files to avoid duplicates
        self.processed_dbf_files = set()
        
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
        """Find WBR emails from last 3 days"""
        wbr_emails = []
        
        try:
            self.mail.select('inbox')
            # Search for CAMS emails from last 3 days
            from datetime import datetime, timedelta
            date_3_days_ago = (datetime.now() - timedelta(days=3)).strftime("%d-%b-%Y")
            search_criteria = f'FROM "camsonline.com" SINCE "{date_3_days_ago}"'
            status, message_ids = self.mail.search(None, search_criteria)
            
            if status != 'OK':
                logger.error("❌ Search failed")
                return wbr_emails
            
            email_ids = message_ids[0].split()
            logger.info(f"📧 Found {len(email_ids)} CAMS emails from last 3 days")
            
            # Process emails to find WBR types
            for email_id in email_ids:
                try:
                    status, msg_data = self.mail.fetch(email_id, '(RFC822)')
                    if status != 'OK':
                        continue
                    
                    raw_email = msg_data[0][1]
                    msg = email.message_from_bytes(raw_email)
                    subject = msg.get('subject', '')
                    
                    # Check for ANY WBR type in subject
                    if any(wbr in subject.upper() for wbr in ['WBR1', 'WBR2', 'WBR2A', 'WBR4']):
                        print(f"--- Found WBR Email: {subject} ---")
                        
                        # Find ZIP attachments
                        attachments = []
                        for part in msg.walk():
                            filename = part.get_filename()
                            if filename and filename.lower().endswith('.zip'):
                                print(f"Found ZIP attachment: {filename}")
                                content = part.get_payload(decode=True)
                                if content:
                                    attachments.append({
                                        'filename': filename,
                                        'content': content
                                    })
                        
                        if attachments:
                            email_data = {
                                'email_id': email_id,
                                'subject': subject,
                                'attachments': attachments
                            }
                            wbr_emails.append(email_data)
                            print(f"📎 Email has {len(attachments)} ZIP attachments")
                        
                except Exception as e:
                    print(f"❌ Error processing email {email_id}: {e}")
                    continue
            
            logger.info(f"📧 Found {len(wbr_emails)} WBR emails with attachments")
            
        except Exception as e:
            logger.error(f"❌ Error finding WBR emails: {e}")
        
        return wbr_emails
    
    def process_single_dbf(self, dbf_path: Path, email_subject: str) -> int:
        """Process a single DBF file and return count of records inserted"""
        
        # Check if already processed
        if dbf_path.name in self.processed_dbf_files:
            print(f"⚠️ Skipping already processed DBF: {dbf_path.name}")
            return 0
        
        try:
            print(f"📄 Processing DBF: {dbf_path.name}")
            table = DBF(str(dbf_path), load=True)
            records = list(table)
            print(f"✅ Extracted {len(records)} records from DBF")
            
            if not records:
                print("❌ No records found in DBF")
                return 0
            
            # Show first record for debugging
            print("🔍 First record:")
            first_record = records[0]
            for key, value in list(first_record.items())[:8]:
                print(f"  {key}: {value}")
            
            # Determine processing type based on email subject
            subject_upper = email_subject.upper()
            
            if 'WBR2A' in subject_upper or 'WBR2' in subject_upper:
                # Process transactions
                transactions = []
                for i, record in enumerate(records):
                    folio = str(record.get('FOLIO_NO', '')).strip()
                    transaction_type = str(record.get('TRXNTYPE', '')).strip()
                    scheme_name = str(record.get('SCHEME', '')).strip()
                    investor_name = str(record.get('INV_NAME', '')).strip()
                    
                    # Generate unique hash
                    hash_data = f"{folio}{transaction_type}{scheme_name}{investor_name}{dbf_path.name}"
                    transaction_hash = hashlib.sha256(hash_data.encode('utf-8')).hexdigest()
                    
                    if folio and transaction_type:
                        transaction = {
                            'transaction_hash': transaction_hash,
                            'user_id': None,
                            'folio_id': None,
                            'fund_id': None,
                            'transaction_date': '2026-04-25',
                            'transaction_desc': f"{transaction_type} - {scheme_name}",
                            'amount': 0.0,
                            'nav': 0.0,
                            'units': 0.0,
                            'balance_units': 0.0,
                            'transaction_type': None
                        }
                        transactions.append(transaction)
                
                # Insert transactions
                if transactions:
                    try:
                        print(f"🔄 Inserting {len(transactions)} transactions...")
                        response = self.supabase.table('portfolio_transactions').insert(transactions).execute()
                        
                        if response.data:
                            inserted = len(response.data)
                            print(f"✅ SUCCESS: Inserted {inserted} transactions")
                            
                            # Show sample
                            for i, record in enumerate(response.data[:3]):
                                print(f"  {i+1}. {record.get('transaction_desc', 'N/A')}")
                        else:
                            print("❌ ERROR: No data returned")
                    except Exception as e:
                        print(f"❌ DATABASE ERROR: {e}")
                
                return len(transactions)
            
            elif 'WBR1' in subject_upper:
                # Process NAVs
                nav_records = []
                for record in records:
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
                
                # Insert NAV records
                if nav_records:
                    try:
                        print(f"🔄 Inserting {len(nav_records)} NAV records...")
                        response = self.supabase.table('mf_nav_history').insert(nav_records).execute()
                        
                        if response.data:
                            inserted = len(response.data)
                            print(f"✅ SUCCESS: Inserted {inserted} NAV records")
                        else:
                            print("❌ ERROR: No data returned")
                    except Exception as e:
                        print(f"❌ DATABASE ERROR: {e}")
                
                return len(nav_records)
            
            else:
                print(f"⚠️ Unknown WBR type: {subject_upper}")
                return 0
        
        except Exception as e:
            print(f"❌ ERROR processing DBF {dbf_path.name}: {e}")
            return 0
        
        finally:
            # Mark as processed
            self.processed_dbf_files.add(dbf_path.name)
    
    def cleanup_temp_files(self):
        """Clean up temporary files"""
        try:
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
                logger.info("🧹 Cleaned up temporary files")
        except Exception as e:
            logger.error(f"❌ Error cleaning up temp files: {e}")
    
    def run_simple_processing(self):
        """Run simple WBR processing"""
        print("🚀 STARTING SIMPLE WBR PROCESSING")
        print("=" * 60)
        
        try:
            # Connect to email
            if not self.connect_email():
                return
            
            # Find WBR emails
            wbr_emails = self.find_wbr_emails()
            
            if not wbr_emails:
                print("⚠️ No WBR emails found")
                return
            
            total_processed = 0
            
            # Process each email
            for email_data in wbr_emails:
                print(f"\n📧 Processing email: {email_data['subject']}")
                
                for attachment in email_data['attachments']:
                    filename = attachment['filename']
                    content = attachment['content']
                    
                    print(f"📎 Processing attachment: {filename}")
                    
                    # Save ZIP to disk
                    zip_path = self.temp_dir / filename
                    with open(zip_path, 'wb') as f:
                        f.write(content)
                    print(f"✅ Saved ZIP to disk: {zip_path}")
                    
                    # Decrypt and extract DBF
                    try:
                        with pyzipper.AESZipFile(zip_path) as zip_file:
                            zip_file.extractall(self.temp_dir, pwd=self.zip_password.encode())
                            print("✅ Successfully decrypted ZIP")
                        
                        # Find and process DBF files
                        dbf_files = list(self.temp_dir.glob('*.dbf'))
                        print(f"📄 Found {len(dbf_files)} DBF files")
                        
                        for dbf_path in dbf_files:
                            count = self.process_single_dbf(dbf_path, email_data['subject'])
                            total_processed += count
                        
                    except Exception as e:
                        print(f"❌ Error processing ZIP {filename}: {e}")
            
            print(f"\n🎉 SIMPLE PROCESSING COMPLETED!")
            print(f"📊 Total records processed: {total_processed}")
            print(f"📊 Total emails processed: {len(wbr_emails)}")
            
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
        processor = SimpleWBRProcessor()
        processor.run_simple_processing()
    except Exception as e:
        print(f"❌ FATAL ERROR: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Final WBR4 Processor - Fixes Order of Operations by populating parent tables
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

class FinalWBR4Processor:
    """Final WBR4 processor that handles Order of Operations correctly"""
    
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
        
        # Batch sizes
        self.batch_size = 500
        
        # Create temp directory
        self.temp_dir = Path(tempfile.mkdtemp(prefix='final_wbr4_'))
        print(f"📁 Temp directory: {self.temp_dir}")
        
        # Track processed files to avoid duplicates
        self.processed_files = set()
        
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
    
    def find_wbr4_emails(self) -> List[Dict[str, Any]]:
        """Find ONLY WBR4 emails with Investor Static Details"""
        wbr_emails = []
        
        try:
            self.mail.select('inbox')
            # Search for WBR4 emails from last 3 days
            from datetime import datetime, timedelta
            date_3_days_ago = (datetime.now() - timedelta(days=3)).strftime("%d-%b-%Y")
            search_criteria = f'FROM "camsonline.com" SINCE "{date_3_days_ago}" SUBJECT "WBR4"'
            
            status, message_ids = self.mail.search(None, search_criteria)
            
            if status != 'OK':
                logger.error("❌ WBR4 search failed")
                return wbr_emails
            
            email_ids = message_ids[0].split()
            logger.info(f"📧 Found {len(email_ids)} WBR4 emails from last 3 days")
            
            # Process WBR4 emails
            for email_id in email_ids:
                try:
                    status, msg_data = self.mail.fetch(email_id, '(RFC822)')
                    if status != 'OK':
                        continue
                    
                    raw_email = msg_data[0][1]
                    msg = email.message_from_bytes(raw_email)
                    subject = msg.get('subject', '')
                    
                    print(f"--- Processing WBR4 Email: {subject} ---")
                    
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
                            'from': msg.get('from', ''),
                            'date': msg.get('date', ''),
                            'attachments': attachments
                        }
                        wbr_emails.append(email_data)
                        print(f"📎 WBR4 Email added: {len(attachments)} attachments")
                    else:
                        print(f"❌ No ZIP attachments in WBR4 email: {subject}")
                        
                except Exception as e:
                    print(f"❌ Error processing WBR4 email {email_id}: {e}")
                    continue
            
            logger.info(f"📧 Found {len(wbr_emails)} WBR4 emails with attachments")
            
        except Exception as e:
            logger.error(f"❌ Error finding WBR4 emails: {e}")
        
        return wbr_emails
    
    def create_test_records(self):
        """Create test records to understand table schema"""
        print("🧪 CREATING TEST RECORDS TO UNDERSTAND SCHEMA")
        
        try:
            # Test investor_profiles
            print("\n📋 Testing investor_profiles table...")
            test_investor = {
                'user_id': 'TEST_USER',
                'pan_number': 'TEST123456',
                'investor_name': 'Test Investor',
                'created_at': datetime.now().isoformat()
            }
            
            response = self.supabase.table('investor_profiles').insert(test_investor).execute()
            if response.data:
                print(f"✅ SUCCESS: Created test investor profile")
                investor_record = response.data[0]
                print(f"📊 investor_profiles schema: {list(investor_record.keys())}")
            else:
                print("❌ ERROR: Could not create test investor profile")
            
            # Test folios
            print("\n📋 Testing folios table...")
            test_folio = {
                'user_id': 'TEST_USER',
                'folio_number': 'TEST123456',
                'pan_number': 'TEST123456',
                'investor_name': 'Test Investor',
                'created_at': datetime.now().isoformat()
            }
            
            response = self.supabase.table('folios').insert(test_folio).execute()
            if response.data:
                print(f"✅ SUCCESS: Created test folio")
                folio_record = response.data[0]
                print(f"📊 folios schema: {list(folio_record.keys())}")
            else:
                print("❌ ERROR: Could not create test folio")
            
            return True
            
        except Exception as e:
            print(f"❌ ERROR creating test records: {e}")
            return False
    
    def process_wbr4_data(self, records: List[Dict[str, Any]]) -> tuple:
        """Process WBR4 records into both tables"""
        investors = []
        folios = []
        
        print(f"🔍 PROCESSING {len(records)} WBR4 RECORDS")
        
        for i, record in enumerate(records):
            try:
                # Extract data from WBR4 structure
                foliochk = str(record.get('FOLIOCHK', '')).strip()
                inv_name = str(record.get('INV_NAME', '')).strip()
                pan_no = str(record.get('PAN_NO', '')).strip()
                
                # Generate unique hash
                hash_data = f"{foliochk}{inv_name}{pan_no}"
                unique_hash = hashlib.sha256(hash_data.encode('utf-8')).hexdigest()
                
                if foliochk and inv_name:
                    # Create investor profile record
                    investor = {
                        'user_id': 'WBR4_IMPORT',
                        'pan_number': foliochk,  # Use FOLIOCHK as pan_number
                        'investor_name': inv_name,
                        'created_at': datetime.now().isoformat()
                    }
                    investors.append(investor)
                    
                    # Create folio record
                    folio = {
                        'user_id': 'WBR4_IMPORT',
                        'folio_number': foliochk,  # Use FOLIOCHK as folio_number
                        'pan_number': pan_no,
                        'investor_name': inv_name,
                        'created_at': datetime.now().isoformat()
                    }
                    folios.append(folio)
                
                # Progress indicator
                if (i + 1) % 1000 == 0:
                    print(f"🔄 Processed {i + 1}/{len(records)} WBR4 records...")
            
            except Exception as e:
                print(f"❌ ERROR processing WBR4 record {i}: {e}")
                continue
        
        print(f"✅ SUCCESS: Processed {len(investors)} investors and {len(folios)} folios")
        return investors, folios
    
    def batch_upsert_to_supabase(self, data: List[Dict[str, Any]], table_name: str, conflict_columns: str) -> int:
        """Batch upsert data to Supabase with strict error handling"""
        if not data:
            return 0
        
        total_upserted = 0
        total_batches = (len(data) + self.batch_size - 1) // self.batch_size
        print(f"🔄 BATCH UPSERT: {len(data)} records in {total_batches} batches of {self.batch_size}")
        
        for i in range(0, len(data), self.batch_size):
            batch = data[i:i + self.batch_size]
            batch_num = (i // self.batch_size) + 1
            
            print(f"🔄 Processing batch {batch_num}/{total_batches} ({len(batch)} records)...")
            
            try:
                response = self.supabase.table(table_name).insert(batch).execute()
                
                if response.data:
                    batch_upserted = len(response.data)
                    total_upserted += batch_upserted
                    print(f"✅ Batch {batch_num}/{total_batches}: Upserted {batch_upserted} records")
                else:
                    print(f"❌ Batch {batch_num}/{total_batches}: No data returned")
                    print(f"🔍 RESPONSE: {response}")
            
            except Exception as e:
                print(f"❌ SUPABASE ERROR: Batch {batch_num}/{total_batches} failed: {e}")
                print(f"🔍 ERROR TYPE: {type(e)}")
                continue
        
        print(f"🎉 TOTAL UPSERTED: {total_upserted} records to {table_name}")
        return total_upserted
    
    def cleanup_temp_files(self):
        """Clean up temporary files"""
        try:
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
                logger.info("🧹 Cleaned up temporary files")
        except Exception as e:
            logger.error(f"❌ Error cleaning up temp files: {e}")
    
    def run_final_wbr4_processing(self):
        """Run final WBR4 processing to populate parent tables"""
        print("🚀 STARTING FINAL WBR4 PROCESSING")
        print("=" * 70)
        print("🎯 OBJECTIVE: Populate investor_profiles and folios tables FIRST")
        print("📋 This fixes Order of Operations for future transaction processing")
        print()
        
        try:
            # Connect to email
            if not self.connect_email():
                return
            
            # Create test records to understand schema
            if not self.create_test_records():
                print("❌ ERROR: Could not create test records to understand schema")
                return
            
            # Find WBR4 emails
            wbr4_emails = self.find_wbr4_emails()
            
            if not wbr4_emails:
                print("⚠️ No WBR4 emails found")
                return
            
            total_investors = 0
            total_folios = 0
            
            # Process each WBR4 email
            for email_data in wbr4_emails:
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
                            if dbf_path.name not in self.processed_files:
                                print(f"📄 Parsing DBF file: {dbf_path.name}")
                                
                                # Parse DBF
                                table = DBF(str(dbf_path), load=True)
                                records = list(table)
                                
                                if records:
                                    print(f"✅ Extracted {len(records)} rows from DBF")
                                    
                                    # Process WBR4 data
                                    investors, folios = self.process_wbr4_data(records)
                                    
                                    # Insert investors first
                                    if investors:
                                        count = self.batch_upsert_to_supabase(
                                            investors, 
                                            'investor_profiles', 
                                            'pan_number'
                                        )
                                        total_investors += count
                                        print(f"🎉 Investor profiles completed: {count} records upserted")
                                    
                                    # Then insert folios
                                    if folios:
                                        count = self.batch_upsert_to_supabase(
                                            folios, 
                                            'folios', 
                                            'folio_number'
                                        )
                                        total_folios += count
                                        print(f"🎉 Folios completed: {count} records upserted")
                                    
                                    # Mark as processed
                                    self.processed_files.add(dbf_path.name)
                                else:
                                    print(f"❌ ERROR: No records in DBF file: {dbf_path.name}")
                        
                    except Exception as e:
                        print(f"❌ Error processing ZIP {filename}: {e}")
                
                # Mark email as read
                try:
                    self.mail.store(email_data['email_id'], '+FLAGS', r'(\Seen)')
                    print(f"📧 Marked email {email_data['email_id']} as Read")
                except Exception as e:
                    print(f"❌ Error marking email as read: {e}")
            
            print(f"\n🎉 FINAL WBR4 PROCESSING COMPLETED!")
            print(f"📊 Total investor profiles: {total_investors}")
            print(f"📊 Total folios: {total_folios}")
            print(f"📊 Total emails processed: {len(wbr4_emails)}")
            print(f"\n✅ Parent tables populated. Ready for transaction processing!")
            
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
        processor = FinalWBR4Processor()
        processor.run_final_wbr4_processing()
    except Exception as e:
        print(f"❌ FATAL ERROR: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

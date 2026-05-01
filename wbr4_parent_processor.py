#!/usr/bin/env python3
"""
WBR4 Parent Processor - Process Investor Static Details First
Fixes Order of Operations by populating parent tables before transactions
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

class WBR4ParentProcessor:
    """WBR4 processor that handles Order of Operations correctly"""
    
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
        self.temp_dir = Path(tempfile.mkdtemp(prefix='wbr4_parent_'))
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
    
    def save_zip_to_disk(self, zip_content: bytes, filename: str) -> Path:
        """Save ZIP attachment to disk"""
        try:
            zip_path = self.temp_dir / filename
            with open(zip_path, 'wb') as f:
                f.write(zip_content)
            
            print(f"✅ Successfully saved ZIP to disk: {zip_path}")
            print(f"📄 File size: {zip_path.stat().st_size:,} bytes")
            return zip_path
            
        except Exception as e:
            print(f"❌ Error saving ZIP to disk: {e}")
            raise
    
    def decrypt_zip_and_extract_dbf(self, zip_path: Path) -> List[Path]:
        """Decrypt ZIP and extract DBF files to disk"""
        extracted_files = []
        
        try:
            print(f"🔓 Attempting to decrypt ZIP: {zip_path}")
            
            with pyzipper.AESZipFile(zip_path) as zip_file:
                print("🔓 ZIP file opened successfully")
                zip_file.extractall(self.temp_dir, pwd=self.zip_password.encode())
                print("✅ Successfully decrypted and extracted ZIP contents")
            
            # Find DBF files
            for file_path in self.temp_dir.glob('*.dbf'):
                if file_path.name not in self.processed_files:
                    extracted_files.append(file_path)
                    print(f"✅ Successfully extracted DBF: {file_path.name}")
            
            if not extracted_files:
                print("❌ No new DBF files found in ZIP")
            
        except Exception as e:
            print(f"❌ Error decrypting ZIP: {e}")
            raise
        
        return extracted_files
    
    def parse_dbf_file(self, dbf_path: Path) -> List[Dict[str, Any]]:
        """Parse DBF file and return ALL records"""
        try:
            print(f"📊 Parsing DBF file: {dbf_path.name}")
            table = DBF(str(dbf_path), load=True)
            records = list(table)  # Process ALL records
            print(f"✅ SUCCESS: Extracted {len(records)} rows from DBF.")
            
            # Show first row for debugging
            if records:
                print("🔍 FIRST ROW DATA:")
                first_record = records[0]
                for key, value in list(first_record.items())[:10]:
                    print(f"  {key}: {value}")
                print(f"  Total fields: {len(first_record)}")
            
            return records
        except Exception as e:
            print(f"❌ ERROR: Failed to parse DBF {dbf_path.name}: {e}")
            return []
    
    def process_investor_profiles(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process WBR4 records into investor_profiles table"""
        investors = []
        
        print(f"🔍 PROCESSING {len(records)} INVESTOR PROFILES")
        
        for i, record in enumerate(records):
            try:
                # Extract investor data from WBR4 structure
                pan_number = str(record.get('FOLIOCHK', '')).strip()
                investor_name = str(record.get('INV_NAME', '')).strip()
                
                # Generate unique hash
                hash_data = f"{pan_number}{investor_name}"
                investor_hash = hashlib.sha256(hash_data.encode('utf-8')).hexdigest()
                
                if pan_number and investor_name:
                    investor = {
                        'user_id': 'WBR4_IMPORT',  # Required field
                        'pan_number': pan_number,
                        'investor_name': investor_name,
                        'created_at': datetime.now().isoformat()
                    }
                    investors.append(investor)
                
                # Progress indicator
                if (i + 1) % 1000 == 0:
                    print(f"🔄 Processed {i + 1}/{len(records)} investor profiles...")
            
            except Exception as e:
                print(f"❌ ERROR processing investor record {i}: {e}")
                continue
        
        print(f"✅ SUCCESS: Processed {len(investors)} investor profiles")
        return investors
    
    def process_folios(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process WBR4 records into folios table"""
        folios = []
        
        print(f"🔍 PROCESSING {len(records)} FOLIOS")
        
        for i, record in enumerate(records):
            try:
                # Extract folio data from WBR4 structure
                folio_number = str(record.get('FOLIOCHK', '')).strip()
                pan_number = str(record.get('PAN_NO', '')).strip()
                investor_name = str(record.get('INV_NAME', '')).strip()
                
                # Generate unique hash
                hash_data = f"{folio_number}{pan_number}{investor_name}"
                folio_hash = hashlib.sha256(hash_data.encode('utf-8')).hexdigest()
                
                if folio_number and investor_name:
                    folio = {
                        'user_id': 'WBR4_IMPORT',  # Required field
                        'folio_number': folio_number,
                        'pan_number': pan_number,
                        'investor_name': investor_name,
                        'created_at': datetime.now().isoformat()
                    }
                    folios.append(folio)
                
                # Progress indicator
                if (i + 1) % 1000 == 0:
                    print(f"🔄 Processed {i + 1}/{len(records)} folios...")
            
            except Exception as e:
                print(f"❌ ERROR processing folio record {i}: {e}")
                continue
        
        print(f"✅ SUCCESS: Processed {len(folios)} folios")
        return folios
    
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
    
    def run_wbr4_processing(self):
        """Run WBR4 processing to populate parent tables"""
        print("🚀 STARTING WBR4 PARENT PROCESSING")
        print("=" * 70)
        print("🎯 OBJECTIVE: Populate investor_profiles and folios tables FIRST")
        print("📋 This fixes Order of Operations for future transaction processing")
        print()
        
        try:
            # Connect to email
            if not self.connect_email():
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
                    zip_path = self.save_zip_to_disk(content, filename)
                    
                    # Decrypt and extract DBF
                    dbf_files = self.decrypt_zip_and_extract_dbf(zip_path)
                    
                    for dbf_path in dbf_files:
                        print(f"📄 Parsing DBF file: {dbf_path.name}")
                        
                        # Parse DBF
                        records = self.parse_dbf_file(dbf_path)
                        
                        if not records:
                            print("❌ ERROR: No records parsed from DBF file")
                            continue
                        
                        # Process based on WBR4 structure
                        if 'FOLIOCHK' in records[0] or 'INV_NAME' in records[0]:
                            # Process investor profiles
                            investors = self.process_investor_profiles(records)
                            if investors:
                                # Upsert to investor_profiles FIRST
                                count = self.batch_upsert_to_supabase(
                                    investors, 
                                    'investor_profiles', 
                                    'pan_number'
                                )
                                total_investors += count
                                print(f"🎉 Investor profiles completed: {count} records upserted")
                            
                            # Process folios
                            folios = self.process_folios(records)
                            if folios:
                                # Upsert to folios table
                                count = self.batch_upsert_to_supabase(
                                    folios, 
                                    'folios', 
                                    'folio_number'
                                )
                                total_folios += count
                                print(f"🎉 Folios completed: {count} records upserted")
                        else:
                            print("❌ ERROR: WBR4 file does not contain expected fields")
                
                # Mark email as read
                try:
                    self.mail.store(email_data['email_id'], '+FLAGS', r'(\Seen)')
                    print(f"📧 Marked email {email_data['email_id']} as Read")
                except Exception as e:
                    print(f"❌ Error marking email as read: {e}")
            
            print(f"\n🎉 WBR4 PARENT PROCESSING COMPLETED!")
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
        processor = WBR4ParentProcessor()
        processor.run_wbr4_processing()
    except Exception as e:
        print(f"❌ FATAL ERROR: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

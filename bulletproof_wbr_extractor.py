#!/usr/bin/env python3
"""
Bulletproof WBR1 & WBR2A Email Attachment Extractor
Fixes the robust multipart email parsing and disk-based extraction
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

class BulletproofWBRExtractor:
    """Bulletproof WBR extractor with robust attachment parsing"""
    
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
        print(f"🔑 ZIP Password: {self.zip_password}")
        
        # Create temp directory
        self.temp_dir = Path(tempfile.mkdtemp(prefix='wbr_extraction_'))
        print(f"📁 Temp directory: {self.temp_dir}")
        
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
        """Find WBR1 and WBR2A emails with ZIP attachments"""
        wbr_emails = []
        
        try:
            self.mail.select('inbox')
            # Search for recent CAMS emails with ZIP attachments
            search_criteria = 'FROM "camsonline.com" SINCE "25-Apr-2026"'
            status, message_ids = self.mail.search(None, search_criteria)
            
            if status != 'OK':
                logger.error("❌ Search failed")
                return wbr_emails
            
            email_ids = message_ids[0].split()
            logger.info(f"📧 Found {len(email_ids)} recent CAMS emails")
            
            # Process emails to find ZIP attachments
            for email_id in email_ids:
                try:
                    status, msg_data = self.mail.fetch(email_id, '(RFC822)')
                    if status != 'OK':
                        continue
                    
                    raw_email = msg_data[0][1]
                    msg = email.message_from_bytes(raw_email)
                    subject = msg.get('subject', '')
                    
                    print(f"--- Processing Email Subject: {subject} ---")
                    
                    # ROBUST: Parse all parts for ZIP attachments
                    attachments = []
                    for part in msg.walk():
                        filename = part.get_filename()
                        
                        # CRITICAL: Check filename regardless of Content-Type
                        if filename and filename.lower().endswith('.zip'):
                            print(f"Found ZIP attachment: {filename}")
                            
                            # Get the content
                            content = part.get_payload(decode=True)
                            if content:
                                attachments.append({
                                    'filename': filename,
                                    'content': content
                                })
                                print(f"✅ ZIP attachment content extracted: {len(content)} bytes")
                            else:
                                print(f"❌ No content found for attachment: {filename}")
                    
                    # Check if this email has WBR1/WBR2A content and ZIP attachments
                    if attachments and ('WBR1' in subject.upper() or 'WBR2A' in subject.upper() or 'WBR4' in subject.upper()):
                        print(f"📎 Found WBR email with ZIP: {subject}")
                        
                        email_data = {
                            'email_id': email_id.decode(),
                            'subject': subject,
                            'from': msg.get('from', ''),
                            'date': msg.get('date', ''),
                            'attachments': attachments
                        }
                        wbr_emails.append(email_data)
                        print(f"📎 Email added to processing list: {len(attachments)} attachments")
                    elif attachments:
                        print(f"📎 Found ZIP attachments but not WBR1/WBR2A: {subject}")
                        
                except Exception as e:
                    print(f"❌ Error processing email {email_id}: {e}")
                    continue
            
            logger.info(f"📧 Found {len(wbr_emails)} WBR1/WBR2A emails with attachments")
            
        except Exception as e:
            logger.error(f"❌ Error finding WBR emails: {e}")
        
        return wbr_emails
    
    def save_zip_to_disk(self, zip_content: bytes, filename: str) -> Path:
        """Save ZIP attachment to disk"""
        try:
            zip_path = self.temp_dir / filename
            with open(zip_path, 'wb') as f:
                f.write(zip_content)
            
            print(f"Successfully saved ZIP to disk: {zip_path}")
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
            print(f"🔑 Using password: {self.zip_password}")
            
            # CRITICAL: Use password as bytes
            with pyzipper.AESZipFile(zip_path) as zip_file:
                print("🔓 ZIP file opened successfully")
                
                # Extract all files to temp directory
                zip_file.extractall(self.temp_dir, pwd=self.zip_password.encode())
                print("✅ Successfully decrypted and extracted ZIP contents")
            
            # Find DBF files
            for file_path in self.temp_dir.glob('*.dbf'):
                extracted_files.append(file_path)
                print(f"Successfully decrypted and extracted DBF: {file_path.name}")
            
            if not extracted_files:
                print("❌ No DBF files found in extracted ZIP")
                # List all extracted files for debugging
                all_files = list(self.temp_dir.glob('*'))
                print(f"📁 All extracted files: {[f.name for f in all_files]}")
            
        except Exception as e:
            print(f"❌ Error decrypting ZIP: {e}")
            raise
        
        return extracted_files
    
    def parse_dbf_file(self, dbf_path: Path) -> List[Dict[str, Any]]:
        """Parse DBF file and return records"""
        try:
            print(f"📊 Parsing DBF file: {dbf_path}")
            table = DBF(str(dbf_path), load=True)
            records = list(table)
            
            print(f"✅ SUCCESS: Extracted {len(records)} rows from DBF.")
            
            # CRITICAL: Show first row for debugging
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
    
    def process_wbr2a_transactions(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process WBR2A transactions with 10-row acid test"""
        transactions = []
        
        # CRITICAL: Only process first 10 rows for acid test
        records_to_process = records[:10]
        print(f"🔍 ACID TEST: Processing first {len(records_to_process)} rows from {len(records)} total")
        
        for i, record in enumerate(records_to_process):
            try:
                rta_ref_number = str(record.get('RTA_REF_NO', '')).strip()
                folio = str(record.get('FOLIO_NO', '')).strip()
                transaction_date = str(record.get('TRXN_DATE', '')).strip()
                amount = float(record.get('AMOUNT', 0)) if record.get('AMOUNT') else 0.0
                
                # Generate idempotency hash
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
        """Process WBR1 NAVs with 10-row acid test"""
        nav_records = []
        
        # CRITICAL: Only process first 10 rows for acid test
        records_to_process = records[:10]
        print(f"🔍 ACID TEST: Processing first {len(records_to_process)} rows from {len(records)} total")
        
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
    
    def upsert_to_supabase(self, data: List[Dict[str, Any]], table_name: str, conflict_columns: str) -> int:
        """Upsert data to Supabase with strict error handling"""
        if not data:
            return 0
        
        print(f"🔄 Attempting to upsert {len(data)} records to {table_name}")
        
        try:
            response = self.supabase.table(table_name).upsert(
                data, 
                on_conflict=conflict_columns
            ).execute()
            
            if response.data:
                upserted = len(response.data)
                print(f"✅ SUCCESS: Upserted {upserted} records to {table_name}")
                return upserted
            else:
                print(f"❌ ERROR: No data returned from Supabase")
                print(f"🔍 RESPONSE: {response}")
                return 0
        
        except Exception as e:
            print(f"❌ SUPABASE ERROR: {str(e)}")
            print(f"🔍 ERROR TYPE: {type(e)}")
            return 0
    
    def cleanup_temp_files(self):
        """Clean up temporary files"""
        try:
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
                logger.info("🧹 Cleaned up temporary files")
        except Exception as e:
            logger.error(f"❌ Error cleaning up temp files: {e}")
    
    def run_bulletproof_extraction(self):
        """Run bulletproof WBR extraction"""
        print("🚀 STARTING BULLETPROOF WBR EXTRACTION")
        print("=" * 70)
        
        try:
            # Connect to email
            if not self.connect_email():
                return
            
            # Find WBR emails
            wbr_emails = self.find_wbr_emails()
            
            if not wbr_emails:
                print("⚠️ No WBR1/WBR2A emails found")
                return
            
            print(f"📧 Found {len(wbr_emails)} WBR emails to process")
            
            # Process each email
            for email_data in wbr_emails:
                print(f"\n📧 Processing email: {email_data['subject']}")
                
                for attachment in email_data['attachments']:
                    filename = attachment['filename']
                    content = attachment['content']
                    
                    print(f"📎 Processing attachment: {filename}")
                    
                    # Step 1: Save ZIP to disk
                    zip_path = self.save_zip_to_disk(content, filename)
                    
                    # Step 2: Decrypt and extract DBF
                    dbf_files = self.decrypt_zip_and_extract_dbf(zip_path)
                    
                    for dbf_path in dbf_files:
                        print(f"📄 Parsing DBF file: {dbf_path.name}")
                        
                        # Step 3: Parse DBF
                        records = self.parse_dbf_file(dbf_path)
                        
                        if not records:
                            print("❌ ERROR: No records parsed from DBF file")
                            continue
                        
                        # Step 4: Process based on file type
                        filename = dbf_path.name.upper()
                        
                        if 'WBR2A' in filename or 'TRANSACTION' in filename:
                            # Process WBR2A (Historical Transactions)
                            transactions = self.process_wbr2a_transactions(records)
                            if transactions:
                                # Step 5: Upsert to Supabase
                                count = self.upsert_to_supabase(
                                    transactions, 
                                    'portfolio_transactions', 
                                    'transaction_hash'
                                )
                                print(f"🎉 WBR2A completed: {count} records upserted")
                            else:
                                print("❌ ERROR: WBR2A processing failed")
                                
                        elif 'WBR1' in filename or 'NAV' in filename:
                            # Process WBR1 (Historical NAVs)
                            navs = self.process_wbr1_navs(records)
                            if navs:
                                # Step 5: Upsert to Supabase
                                count = self.upsert_to_supabase(
                                    navs, 
                                    'mf_nav_history', 
                                    'scheme_code,nav_date'
                                )
                                print(f"🎉 WBR1 completed: {count} records upserted")
                            else:
                                print("❌ ERROR: WBR1 processing failed")
                                
                        else:
                            print(f"⚠️ Unknown file type: {filename}")
            
            print(f"\n🎉 BULLETPROOF EXTRACTION COMPLETED!")
            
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
        extractor = BulletproofWBRExtractor()
        extractor.run_bulletproof_extraction()
    except Exception as e:
        print(f"❌ FATAL ERROR: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

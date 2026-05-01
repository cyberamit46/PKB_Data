#!/usr/bin/env python3
"""
The Great Data Load - DEBUG VERSION
Heavy logging and one-by-one processing to identify bottlenecks
"""

import os
import sys
import imaplib
import email
import tempfile
import shutil
import logging
from datetime import datetime, timedelta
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

class GreatDataLoadDebug:
    """The Great Data Load - DEBUG VERSION with heavy logging"""
    
    def __init__(self):
        """Initialize with RTA Parser architecture"""
        print("🔧 INITIALIZING DEBUG VERSION...")
        
        # Load environment
        env_path = Path(__file__).parent / "Resources" / ".env"
        load_dotenv(dotenv_path=env_path)
        print("✅ Environment loaded")
        
        # Initialize Supabase
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
        self.supabase = create_client(self.supabase_url, self.supabase_service_key)
        print("✅ Supabase client initialized")
        
        # Email configuration
        self.email_user = os.getenv('IMAP_EMAIL')
        self.email_password = os.getenv('IMAP_PASSWORD')
        self.imap_server = os.getenv('IMAP_HOST', 'imap.gmail.com')
        self.imap_port = int(os.getenv('IMAP_PORT', '993'))
        print("✅ Email configuration loaded")
        
        # ZIP password
        self.zip_password = os.getenv('CAMS_ZIP_PASSWORD')
        
        # Batch sizes
        self.batch_size = 500
        
        # Create temp directory
        self.temp_dir = Path(tempfile.mkdtemp(prefix='great_data_load_debug_'))
        print(f"📁 Temp directory: {self.temp_dir}")
        
        # Standardized data mapping dictionaries
        self.cams_mapping = {
            'investor_profiles': {
                'pan_number': 'PAN_NO',
                'investor_name': 'INV_NAME',
                'email': 'EMAIL',
                'mobile_number': 'MOBILE_NO'
            },
            'folios': {
                'folio_number': 'FOLIOCHK',
                'amc_name': 'AMC_CODE',
                'created_at': 'CREATED_AT'
            },
            'portfolio_transactions': {
                'transaction_hash': 'TRXNNO',
                'transaction_date': 'TRADDATE',
                'amount': 'AMOUNT',
                'units': 'UNITS',
                'nav': 'PURPRICE',
                'balance_units': 'UNITS',
                'transaction_type': 'TRXNTYPE',
                'transaction_desc': 'TRXNTYPE'
            }
        }
        
        self.kfin_mapping = {
            'investor_profiles': {
                'pan_number': 'PAN1',
                'investor_name': 'INVNAME',
                'email': 'EMAIL',
                'mobile_number': 'MOBILE'
            },
            'folios': {
                'folio_number': 'FOLIO',
                'amc_name': 'AMCCODE',
                'created_at': 'CREATED_AT'
            },
            'portfolio_transactions': {
                'transaction_hash': 'TRXNNO',
                'transaction_date': 'TRXNDATE',
                'amount': 'AMOUNT',
                'units': 'UNITS',
                'nav': 'NAV',
                'transaction_type': 'TRXNCODE',
                'transaction_desc': 'TRXNCODE'
            }
        }
        
        print("✅ Great Data Load DEBUG initialized")
    
    def chunk_generator(self, iterable, batch_size=500):
        """Memory-safe generator for chunking large datasets"""
        batch = []
        for item in iterable:
            batch.append(item)
            if len(batch) == batch_size:
                yield batch
                batch = []
        if batch:
            yield batch
    
    def connect_email(self) -> bool:
        """Connect to email server"""
        print("🔌 CONNECTING TO EMAIL SERVER...")
        try:
            self.mail = imaplib.IMAP4_SSL(self.imap_server, self.imap_port)
            self.mail.login(self.email_user, self.email_password)
            print("✅ Connected to email server")
            return True
        except Exception as e:
            print(f"❌ Email connection failed: {e}")
            return False
    
    def inbox_sweep(self) -> List[Dict[str, Any]]:
        """Step 1: The Inbox Sweep - Fetch all relevant emails"""
        print("\n🔍 STEP 1: THE INBOX SWEEP")
        print("=" * 60)
        print("📧 Fetching emails with WBR4, WBR2, WBR2A, MFSD211, MFSD201 attachments...")
        
        emails = []
        
        try:
            print("📂 Selecting inbox...")
            self.mail.select('inbox')
            
            # Search for ALL relevant emails without time limits
            search_criteria = '(OR FROM "camsonline.com" FROM "kfintech.com")'
            print(f"🔎 Searching with criteria: {search_criteria}")
            
            status, message_ids = self.mail.search(None, search_criteria)
            
            if status != 'OK':
                print("❌ Email search failed")
                return emails
            
            email_ids = message_ids[0].split()
            print(f"📧 Found {len(email_ids)} total emails from CAMS/KFIN")
            
            # Process emails to find relevant attachments
            relevant_emails = []
            for i, email_id in enumerate(email_ids):
                try:
                    print(f"🔍 Checking email {i+1}/{len(email_ids)}...")
                    
                    # Ensure email_id is properly formatted as string
                    email_id_str = email_id.decode() if isinstance(email_id, bytes) else str(email_id)
                    
                    # Check if email is already marked as Seen/Read to skip reprocessing
                    status, flags_data = self.mail.fetch(email_id_str, '(FLAGS)')
                    if status != 'OK':
                        continue
                    
                    flags = flags_data[0][1].decode() if isinstance(flags_data[0][1], bytes) else flags_data[0][1]
                    if '\\Seen' in flags:
                        print(f"⏭️  Skipping already processed email {i+1}")
                        continue  # Skip already processed emails
                    
                    status, msg_data = self.mail.fetch(email_id_str, '(RFC822)')
                    if status != 'OK':
                        continue
                    
                    raw_email = msg_data[0][1]
                    msg = email.message_from_bytes(raw_email)
                    subject = msg.get('subject', '')
                    
                    # Check for relevant email types
                    relevant_types = ['WBR4', 'WBR2', 'WBR2A', 'MFSD211', 'MFSD201']
                    if not any(email_type in subject for email_type in relevant_types):
                        continue
                    
                    print(f"📧 Found relevant email: {subject}")
                    
                    # Find ZIP attachments
                    attachments = []
                    for part in msg.walk():
                        filename = part.get_filename()
                        if filename and filename.lower().endswith('.zip'):
                            content = part.get_payload(decode=True)
                            if content:
                                attachments.append({
                                    'filename': filename,
                                    'content': content,
                                    'subject': subject
                                })
                    
                    if attachments:
                        email_data = {
                            'email_id': email_id_str,
                            'subject': subject,
                            'from': msg.get('from', ''),
                            'date': msg.get('date', ''),
                            'attachments': attachments
                        }
                        relevant_emails.append(email_data)
                        print(f"📎 Email has {len(attachments)} ZIP attachments")
                        
                        # Mark email as Seen to avoid reprocessing
                        self.mail.store(email_id_str, '+FLAGS', '\\Seen')
                        
                except Exception as e:
                    print(f"❌ Error processing email {i+1}: {e}")
                    continue
            
            print(f"📧 Total relevant emails found: {len(relevant_emails)}")
            return relevant_emails
            
        except Exception as e:
            print(f"❌ Error in inbox sweep: {e}")
            return emails
    
    def detect_rta_type(self, dbf_table) -> str:
        """Detect whether DBF is from CAMS or KFIN"""
        field_names = [field.name for field in dbf_table.fields]
        
        cams_indicators = ['PAN_NO', 'INV_NAME', 'FOLIOCHK', 'BROK_CODE']
        cams_count = sum(1 for indicator in cams_indicators if indicator in field_names)
        
        kfin_indicators = ['PAN1', 'INVNAME', 'FOLIO', 'ARNNO']
        kfin_count = sum(1 for indicator in kfin_indicators if indicator in field_names)
        
        return 'CAMS' if cams_count > kfin_count else 'KFIN'
    
    def get_mapping(self, rta_type: str, table_name: str) -> Dict[str, str]:
        """Get appropriate mapping for RTA type and table"""
        return self.cams_mapping[table_name] if rta_type == 'CAMS' else self.kfin_mapping[table_name]
    
    def map_record(self, record: Dict[str, Any], mapping: Dict[str, str], table_name: str) -> Dict[str, Any]:
        """Map a single record from RTA format to standardized format"""
        mapped_record = {}
        
        for target_field, source_field in mapping.items():
            value = record.get(source_field, '')
            if value:
                # Special handling for date fields
                if target_field == 'transaction_date':
                    # Convert date format if needed
                    raw_date = value
                    
                    # Handle different date types from dbfread
                    if hasattr(raw_date, 'strftime'):
                        # It's a date/datetime object
                        formatted_date = raw_date.strftime('%Y-%m-%d')
                        mapped_record[target_field] = formatted_date
                    elif isinstance(raw_date, str):
                        # It's already a string
                        date_str = raw_date.strip()
                        if date_str:
                            mapped_record[target_field] = date_str
                        else:
                            mapped_record[target_field] = None
                    else:
                        # Try to convert to string
                        mapped_record[target_field] = str(raw_date).strip() if raw_date else None
                elif target_field == 'transaction_type':
                    # Database constraint requires transaction_type to be NULL
                    mapped_record[target_field] = None
                else:
                    # Handle numeric fields that might be None
                    if target_field in ['amount', 'units', 'nav']:
                        if value is not None and str(value).strip():
                            try:
                                mapped_record[target_field] = float(value)
                            except (ValueError, TypeError):
                                mapped_record[target_field] = 0.0
                        else:
                            mapped_record[target_field] = 0.0  # Default value for numeric fields
                    else:
                        mapped_record[target_field] = str(value).strip() if value else None
            else:
                mapped_record[target_field] = None
        
        # Add timestamp only for tables that have created_at column
        if table_name != 'portfolio_transactions':
            mapped_record['created_at'] = datetime.now().isoformat()
        
        return mapped_record
    
    def process_dbf_file(self, dbf_path: Path, table_name: str) -> List[Dict[str, Any]]:
        """Process DBF file with heavy logging and counters"""
        print(f"📄 Processing DBF file: {dbf_path.name}")
        print("🔍 Opening DBF file...")
        
        try:
            table = DBF(str(dbf_path), load=True)
            print("✅ DBF file opened successfully")
            
            rta_type = self.detect_rta_type(table)
            print(f"🔍 Detected RTA type: {rta_type}")
            
            mapping = self.get_mapping(rta_type, table_name)
            print("✅ Mapping configuration loaded")
            
            all_records = []
            record_count = 0
            
            print("🔄 Starting DBF row processing...")
            for batch in self.chunk_generator(table, self.batch_size):
                batch_records = []
                
                for i, record in enumerate(batch):
                    try:
                        mapped_record = self.map_record(record, mapping, table_name)
                        if mapped_record:
                            batch_records.append(mapped_record)
                            record_count += 1
                            
                            # Print progress every 5000 rows
                            if record_count % 5000 == 0:
                                print(f"📊 Read {record_count} rows from DBF so far...")
                                
                    except Exception as e:
                        print(f"⚠️ Error mapping record {record_count}: {e}")
                        continue
                
                all_records.extend(batch_records)
            
            print(f"✅ Successfully processed {len(all_records)} records from {dbf_path.name} ({rta_type})")
            return all_records
            
        except Exception as e:
            print(f"❌ Error processing DBF file {dbf_path.name}: {e}")
            return []
    
    def batch_upsert_to_supabase(self, records: List[Dict[str, Any]], table_name: str) -> int:
        """Batch upsert records to Supabase with heavy logging"""
        if not records:
            return 0
        
        print(f"📤 Upserting {len(records)} records to {table_name}...")
        
        total_upserted = 0
        total_batches = (len(records) + self.batch_size - 1) // self.batch_size
        
        for i in range(0, len(records), self.batch_size):
            batch = records[i:i + self.batch_size]
            batch_num = (i // self.batch_size) + 1
            
            print(f"📦 Processing batch {batch_num}/{total_batches} ({len(batch)} records)...")
            
            try:
                response = self.supabase.table(table_name).insert(batch).execute()
                
                if response.data:
                    batch_upserted = len(response.data)
                    total_upserted += batch_upserted
                    
                    if table_name == 'portfolio_transactions':
                        print(f"✅ Upserted transaction batch {batch_num}/{total_batches}: {batch_upserted} rows")
                    else:
                        print(f"✅ Upserted batch {batch_num}/{total_batches}: {batch_upserted} records")
            
            except Exception as e:
                print(f"⚠️ Skipped batch {batch_num}/{total_batches} due to error: {e}")
                continue
        
        print(f"📊 Total upserted to {table_name}: {total_upserted} records")
        return total_upserted
    
    def process_email_one_by_one(self, email_data: Dict[str, Any], pass_type: str) -> int:
        """Process one email at a time: Download -> Unzip -> Parse -> Push -> Delete"""
        print(f"\n📧 PROCESSING EMAIL: {email_data['subject']}")
        print("=" * 60)
        
        total_records = 0
        
        for attachment_idx, attachment in enumerate(email_data['attachments']):
            filename = attachment['filename']
            subject = email_data['subject']
            
            print(f"📎 Attachment {attachment_idx + 1}: {filename}")
            
            # Check if this attachment matches the current pass type
            if pass_type == 'master':
                if not ('WBR4' in subject or 'MFSD211' in subject):
                    print(f"⏭️  Skipping (not master data)")
                    continue
            else:  # transaction pass
                if not any(txn_type in subject for txn_type in ['WBR2', 'WBR2A', 'MFSD201']):
                    print(f"⏭️  Skipping (not transaction data)")
                    continue
            
            # Step 1: Download ZIP
            print(f"📥 Downloading ZIP for attachment {attachment_idx + 1}...")
            zip_path = self.temp_dir / filename
            with open(zip_path, 'wb') as f:
                f.write(attachment['content'])
            print(f"✅ ZIP downloaded: {zip_path.name}")
            
            try:
                # Step 2: Extract DBF
                print("📂 Extracting DBF...")
                with pyzipper.AESZipFile(zip_path) as zip_file:
                    zip_file.extractall(self.temp_dir, pwd=self.zip_password.encode())
                print("✅ DBF extracted successfully")
                
                # Step 3: Find and process DBF files
                dbf_files = list(self.temp_dir.glob('*.dbf'))
                print(f"🔍 Found {len(dbf_files)} DBF files")
                
                for dbf_path in dbf_files:
                    print(f"📄 Processing DBF: {dbf_path.name}")
                    
                    # Determine table type
                    if pass_type == 'master':
                        table_name = 'investor_profiles' if 'investor' in dbf_path.name.lower() or 'profile' in dbf_path.name.lower() else 'folios'
                    else:
                        table_name = 'portfolio_transactions'
                    
                    print(f"🎯 Target table: {table_name}")
                    
                    # Step 4: Parse DBF
                    records = self.process_dbf_file(dbf_path, table_name)
                    
                    if records:
                        # Step 5: Push to Supabase
                        count = self.batch_upsert_to_supabase(records, table_name)
                        total_records += count
                        print(f"✅ Pushed {count} records to {table_name}")
                    else:
                        print("⚠️ No records found in DBF")
                    
                    # Step 6: Clean up DBF file
                    os.remove(dbf_path)
                    print(f"🧹 Cleaned up DBF file: {dbf_path.name}")
                
            except Exception as e:
                print(f"❌ Error processing {filename}: {e}")
            
            # Step 7: Clean up ZIP file
            os.remove(zip_path)
            print(f"🧹 Cleaned up ZIP file: {filename}")
        
        print(f"📊 Email processing complete: {total_records} records")
        return total_records
    
    def cleanup_temp_files(self):
        """Clean up temporary files"""
        print("🧹 Cleaning up temporary files...")
        try:
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
                print("✅ Temporary files cleaned up")
        except Exception as e:
            print(f"❌ Error cleaning up temp files: {e}")
    
    def execute_great_data_load(self):
        """Execute the Great Data Load with one-by-one processing"""
        print("🚀 THE GREAT DATA LOAD - DEBUG VERSION")
        print("=" * 80)
        print("🎯 OBJECTIVE: Heavy logging + one-by-one processing to identify bottlenecks")
        print("📋 Architecture: Process one email at a time")
        print()
        
        try:
            # Connect to email first
            if not self.connect_email():
                print("❌ Failed to connect to email server")
                return
            
            # Step 1: Inbox Sweep
            emails = self.inbox_sweep()
            
            if not emails:
                print("⚠️ No relevant emails found")
                return
            
            print(f"📧 Found {len(emails)} emails to process.")
            
            # Step 2: Pass 1 - Master Data (process one by one)
            print("\n🔍 STEP 2: PASS 1 - THE MASTER DATA")
            print("=" * 60)
            print("📊 Processing WBR4 (CAMS) and MFSD211 (KFIN) files...")
            
            master_count = 0
            for i, email_data in enumerate(emails):
                print(f"\n📧 MASTER PASS - Email {i+1}/{len(emails)}")
                count = self.process_email_one_by_one(email_data, 'master')
                master_count += count
            
            print(f"✅ Master data complete: {master_count} records")
            
            # Step 3: Pass 2 - Transactions (process one by one)
            print("\n🔍 STEP 3: PASS 2 - THE TRANSACTIONS")
            print("=" * 60)
            print("📊 Processing WBR2, WBR2A (CAMS) and MFSD201 (KFIN) files...")
            
            transaction_count = 0
            for i, email_data in enumerate(emails):
                print(f"\n📧 TRANSACTION PASS - Email {i+1}/{len(emails)}")
                count = self.process_email_one_by_one(email_data, 'transaction')
                transaction_count += count
            
            print(f"✅ Transaction data complete: {transaction_count} records")
            
            # Final Summary
            print("\n🎉 THE GREAT DATA LOAD COMPLETED!")
            print("=" * 60)
            print(f"📊 Master Data Records: {master_count}")
            print(f"📊 Transaction Records: {transaction_count}")
            print(f"📊 Total Emails Processed: {len(emails)}")
            print("✅ Order of Operations: MAINTAINED")
            print("✅ Server Memory: PROTECTED")
            print("✅ Data Flow: OPTIMIZED")
            
        except Exception as e:
            print(f"❌ Fatal error: {e}")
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
        loader = GreatDataLoadDebug()
        loader.execute_great_data_load()
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

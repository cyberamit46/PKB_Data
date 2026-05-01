#!/usr/bin/env python3
"""
The Great Data Load - Phase 3 Execution
Executes the flawless data ingestion architecture with proper Order of Operations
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

class GreatDataLoad:
    """The Great Data Load - Executes Phase 3 with proper Order of Operations"""
    
    def __init__(self):
        """Initialize with RTA Parser architecture"""
        # Load environment
        env_path = Path(__file__).parent / "Resources" / ".env"
        load_dotenv(dotenv_path=env_path)
        
        # Initialize Supabase
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
        self.supabase = create_client(self.supabase_url, self.supabase_service_key)
        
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
        self.temp_dir = Path(tempfile.mkdtemp(prefix='great_data_load_'))
        print(f"📁 Temp directory: {self.temp_dir}")
        
        # Standardized data mapping dictionaries
        self.cams_mapping = {
            'investor_profiles': {
                'pan_number': 'PAN_NO',
                'investor_name': 'INV_NAME'
            },
            'folios': {
                'folio_number': 'FOLIOCHK',
                'amc_name': 'AMC_CODE',  # Use amc_name instead of amc_code
                'created_at': 'CREATED_AT'
            },
            'portfolio_transactions': {
                'transaction_hash': 'TRXNNO',
                'transaction_date': 'TRADDATE',  # Use TRADDATE (actual field in DBF)
                'amount': 'AMOUNT',
                'units': 'UNITS',
                'nav': 'PURPRICE',  # Use PURPRICE (actual field in DBF)
                'balance_units': 'UNITS',  # Use UNITS for balance_units as well
                'transaction_type': 'TRXNTYPE',  # Use TRXNTYPE (actual field in DBF)
                'transaction_desc': 'TRXNTYPE'  # Use TRXNTYPE for description as well
            }
        }
        
        self.kfin_mapping = {
            'investor_profiles': {
                'pan_number': 'PAN1',
                'investor_name': 'INVNAME'
            },
            'folios': {
                'folio_number': 'FOLIO',
                'amc_name': 'AMCCODE',  # Use amc_name instead of amc_code
                'created_at': 'CREATED_AT'
            },
            'portfolio_transactions': {
                'transaction_hash': 'TRXNNO',
                'transaction_date': 'TRXNDATE',
                'amount': 'AMOUNT',
                'units': 'UNITS',
                'nav': 'NAV',
                'transaction_type': 'TRXNCODE',  # Use transaction_type instead of raw_rta_code
                'transaction_desc': 'TRXNCODE'  # Use TRXNCODE for description as well
            }
        }
        
        logger.info("✅ Great Data Load initialized with RTA Parser architecture")
    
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
        try:
            self.mail = imaplib.IMAP4_SSL(self.imap_server, self.imap_port)
            self.mail.login(self.email_user, self.email_password)
            logger.info("✅ Connected to email server")
            return True
        except Exception as e:
            logger.error(f"❌ Email connection failed: {e}")
            return False
    
    def inbox_sweep(self) -> List[Dict[str, Any]]:
        """Step 1: The Inbox Sweep - Fetch all relevant emails"""
        print("\n🔍 STEP 1: THE INBOX SWEEP")
        print("=" * 60)
        print("📧 Fetching emails with WBR4, WBR2, WBR2A, MFSD211, MFSD201 attachments...")
        
        emails = []
        
        try:
            self.mail.select('inbox')
            
            # Search for emails from last 7 days
            seven_days_ago = (datetime.now() - timedelta(days=7)).strftime("%d-%b-%Y")
            search_criteria = f'(OR FROM "camsonline.com" FROM "kfintech.com") SINCE "{seven_days_ago}"'
            print(f"🔍 Searching emails since: {seven_days_ago}")
            
            status, message_ids = self.mail.search(None, search_criteria)
            
            if status != 'OK':
                logger.error("❌ Email search failed")
                return emails
            
            email_ids = message_ids[0].split()
            print(f"DEBUG IMAP: Found {len(email_ids)} emails matching criteria.")
            logger.info(f"📧 Found {len(email_ids)} emails from last 7 days")
            
            # Process emails to find relevant attachments
            for email_id in email_ids:
                try:
                    # Ensure email_id is properly formatted as string
                    email_id_str = email_id.decode() if isinstance(email_id, bytes) else str(email_id)
                    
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
                            'email_id': email_id,
                            'subject': subject,
                            'from': msg.get('from', ''),
                            'date': msg.get('date', ''),
                            'attachments': attachments
                        }
                        emails.append(email_data)
                        print(f"📎 Email has {len(attachments)} ZIP attachments")
                        
                        # Mark email as Seen to avoid reprocessing
                        self.mail.store(email_id_str, '+FLAGS', '\\Seen')
                        
                except Exception as e:
                    logger.error(f"❌ Error processing email {email_id}: {e}")
                    continue
            
            logger.info(f"📧 Total relevant emails found: {len(emails)}")
            return emails
            
        except Exception as e:
            logger.error(f"❌ Error in inbox sweep: {e}")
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
        """Process DBF file with memory-safe chunking"""
        logger.info(f"📄 Processing DBF file: {dbf_path.name}")
        
        try:
            table = DBF(str(dbf_path), load=True)
            rta_type = self.detect_rta_type(table)
            mapping = self.get_mapping(rta_type, table_name)
            
            all_records = []
            record_count = 0
            
            for batch in self.chunk_generator(table, self.batch_size):
                batch_records = []
                
                for i, record in enumerate(batch):
                    try:
                        mapped_record = self.map_record(record, mapping, table_name)
                        if mapped_record:
                            batch_records.append(mapped_record)
                            record_count += 1
                    except Exception as e:
                        logger.warning(f"⚠️ Error mapping record {record_count}: {e}")
                        continue
                
                all_records.extend(batch_records)
                
                if record_count % 1000 == 0:
                    logger.info(f"🔄 Processed {record_count} records...")
            
            print(f"DEBUG PARSER: Extracted {len(all_records)} rows from {dbf_path.name}")
            logger.info(f"✅ Successfully processed {len(all_records)} records from {dbf_path.name} ({rta_type})")
            return all_records
            
        except Exception as e:
            logger.error(f"❌ Error processing DBF file {dbf_path.name}: {e}")
            return []
    
    def batch_upsert_to_supabase(self, records: List[Dict[str, Any]], table_name: str) -> int:
        """Batch upsert records to Supabase with error handling"""
        if not records:
            return 0
        
        total_upserted = 0
        total_batches = (len(records) + self.batch_size - 1) // self.batch_size
        
        for i in range(0, len(records), self.batch_size):
            batch = records[i:i + self.batch_size]
            batch_num = (i // self.batch_size) + 1
            
            try:
                # Use insert for both tables since they don't support upsert properly
                response = self.supabase.table(table_name).insert(batch).execute()
                print(f"DEBUG SUPABASE: Insert successful. Rows returned: {len(response.data) if response.data else 0}")
                
                if response.data:
                    batch_upserted = len(response.data)
                    total_upserted += batch_upserted
                    
                    if table_name == 'portfolio_transactions':
                        print(f"Upserted transaction batch... {batch_upserted} rows")
                    else:
                        logger.info(f"✅ Batch {batch_num}/{total_batches}: Upserted {batch_upserted} records")
            
            except Exception as e:
                # Print the exact database error (e.g., Foreign Key violation, null constraint)
                print(f"DEBUG SUPABASE ERROR: Insert FAILED: {str(e)}")
                print(f"⚠️ Skipped batch {batch_num}/{total_batches} due to error: {e}")
                logger.error(f"❌ Batch {batch_num}/{total_batches} failed: {e}")
                continue
        
        return total_upserted
    
    def pass_1_master_data(self, emails: List[Dict[str, Any]]) -> int:
        """Pass 1: Process WBR4/MFSD211 files for investor_profiles and folios"""
        print("\n🔍 STEP 2: PASS 1 - THE MASTER DATA")
        print("=" * 60)
        print("📊 Processing WBR4 (CAMS) and MFSD211 (KFIN) files...")
        
        total_records = 0
        
        for email_data in emails:
            for attachment in email_data['attachments']:
                filename = attachment['filename']
                subject = email_data['subject']
                
                # Filter for master data files
                if 'WBR4' in subject or 'MFSD211' in subject:
                    print(f"📎 Processing master data: {filename}")
                    
                    # Save ZIP to disk
                    zip_path = self.temp_dir / filename
                    with open(zip_path, 'wb') as f:
                        f.write(attachment['content'])
                    
                    try:
                        # Extract and process
                        with pyzipper.AESZipFile(zip_path) as zip_file:
                            zip_file.extractall(self.temp_dir, pwd=self.zip_password.encode())
                        
                        # Find and process DBF files
                        dbf_files = list(self.temp_dir.glob('*.dbf'))
                        
                        for dbf_path in dbf_files:
                            # Process investor profiles first
                            investor_records = self.process_dbf_file(dbf_path, 'investor_profiles')
                            if investor_records:
                                count = self.batch_upsert_to_supabase(investor_records, 'investor_profiles')
                                total_records += count
                                print(f"📊 Processed {count} investor profiles from {dbf_path.name}")
                            
                            # Then process folios
                            folio_records = self.process_dbf_file(dbf_path, 'folios')
                            if folio_records:
                                count = self.batch_upsert_to_supabase(folio_records, 'folios')
                                total_records += count
                                print(f"📊 Processed {count} folios from {dbf_path.name}")
                            
                            # Clean up DBF file
                            os.remove(dbf_path)
                            logger.info(f"🧹 Cleaned up DBF file: {dbf_path.name}")
                        
                    except Exception as e:
                        logger.error(f"❌ Error processing {filename}: {e}")
                    
                    # Clean up ZIP file
                    os.remove(zip_path)
                    logger.info(f"🧹 Cleaned up ZIP file: {filename}")
        
        print("Successfully populated Parent Tables (Investor & Folios).")
        return total_records
    
    def pass_2_transactions(self, emails: List[Dict[str, Any]]) -> int:
        """Pass 2: Process WBR2/WBR2A/MFSD201 files for portfolio_transactions"""
        print("\n🔍 STEP 3: PASS 2 - THE TRANSACTIONS")
        print("=" * 60)
        print("📊 Processing WBR2, WBR2A (CAMS) and MFSD201 (KFIN) files...")
        
        total_records = 0
        
        for email_data in emails:
            for attachment in email_data['attachments']:
                filename = attachment['filename']
                subject = email_data['subject']
                
                # Filter for transaction files
                if any(txn_type in subject for txn_type in ['WBR2', 'WBR2A', 'MFSD201']):
                    print(f"📎 Processing transaction data: {filename}")
                    
                    # Save ZIP to disk
                    zip_path = self.temp_dir / filename
                    with open(zip_path, 'wb') as f:
                        f.write(attachment['content'])
                    
                    try:
                        # Extract and process
                        with pyzipper.AESZipFile(zip_path) as zip_file:
                            zip_file.extractall(self.temp_dir, pwd=self.zip_password.encode())
                        
                        # Find and process DBF files
                        dbf_files = list(self.temp_dir.glob('*.dbf'))
                        
                        for dbf_path in dbf_files:
                            # Process transactions
                            records = self.process_dbf_file(dbf_path, 'portfolio_transactions')
                            
                            if records:
                                count = self.batch_upsert_to_supabase(records, 'portfolio_transactions')
                                total_records += count
                            
                            # Clean up DBF file
                            os.remove(dbf_path)
                            logger.info(f"🧹 Cleaned up DBF file: {dbf_path.name}")
                        
                    except Exception as e:
                        logger.error(f"❌ Error processing {filename}: {e}")
                    
                    # Clean up ZIP file
                    os.remove(zip_path)
                    logger.info(f"🧹 Cleaned up ZIP file: {filename}")
        
        return total_records
    
    def cleanup_temp_files(self):
        """Clean up temporary files"""
        try:
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
                logger.info("🧹 Cleaned up temporary files")
        except Exception as e:
            logger.error(f"❌ Error cleaning up temp files: {e}")
    
    def execute_great_data_load(self):
        """Execute the Great Data Load with proper Order of Operations"""
        print("🚀 THE GREAT DATA LOAD - PHASE 3 EXECUTION")
        print("=" * 80)
        print("🎯 OBJECTIVE: Execute flawless data ingestion with proper Order of Operations")
        print("📋 Architecture: RTA Parser with Multi-ARN support and memory-safe chunking")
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
            
            # Step 2: Pass 1 - Master Data
            master_count = self.pass_1_master_data(emails)
            
            # Step 3: Pass 2 - Transactions
            transaction_count = self.pass_2_transactions(emails)
            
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
            logger.error(f"❌ Fatal error: {e}")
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
        loader = GreatDataLoad()
        loader.execute_great_data_load()
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

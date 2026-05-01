#!/usr/bin/env python3
"""
CAMS WBR1 NAV Parser
Extracts NAV data from CAMS WBR1 files and uploads to Supabase NAV database
"""

import os
import sys
import tempfile
import shutil
import zipfile
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from typing import List, Dict, Any, Optional
import logging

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

class WBR1NAVParser:
    """CAMS WBR1 NAV Parser for extracting NAV data"""
    
    def __init__(self):
        """Initialize with NAV Supabase credentials"""
        # Load environment from multiple sources
        env_paths = [
            Path(__file__).parent / "Resources" / ".env",
            Path(__file__).parent / "env-nav-temp.txt"
        ]
        
        for env_path in env_paths:
            if env_path.exists():
                load_dotenv(dotenv_path=env_path)
                break
        
        # Initialize Supabase with NAV credentials
        self.supabase_url_nav = os.getenv('SUPABASE_URL_NAV')
        self.supabase_secret_role_key_nav = os.getenv('SUPABASE_SECRET_ROLE_KEY_NAV')
        
        if not all([self.supabase_url_nav, self.supabase_secret_role_key_nav]):
            print("\n❌ Missing required environment variables:")
            print("Please set the following environment variables:")
            print("  SUPABASE_URL_NAV=your_supabase_url_nav")
            print("  SUPABASE_SECRET_ROLE_KEY_NAV=your_supabase_secret_role_key_nav")
            print("\nOr create a .env file in the Resources/ folder with these values.")
            print("Example env-nav-temp.txt has been created for your reference.")
            raise ValueError("Missing required environment variables: SUPABASE_URL_NAV, SUPABASE_SECRET_ROLE_KEY_NAV")
        
        self.supabase_nav = create_client(self.supabase_url_nav, self.supabase_secret_role_key_nav)
        
        # ZIP password
        self.zip_password = os.getenv('CAMS_ZIP_PASSWORD', 'c@ms@wbr')
        
        # Input folder
        self.input_folder = Path(__file__).parent / "input"
        
        logger.info("✅ WBR1 NAV Parser initialized")
    
    def find_wbr1_files(self) -> List[Path]:
        """Find all WBR1 ZIP files in input folder"""
        wbr1_files = []
        
        for zip_file in self.input_folder.glob("*.zip"):
            if "R1" in zip_file.name.upper():
                wbr1_files.append(zip_file)
        
        logger.info(f"📦 Found {len(wbr1_files)} WBR1 files")
        for file in wbr1_files:
            logger.info(f"  📄 {file.name}")
        
        return wbr1_files
    
    def extract_wbr1_zip(self, zip_path: Path) -> Path:
        """Extract WBR1 ZIP file and return temp directory"""
        temp_dir = Path(tempfile.mkdtemp(prefix='wbr1_nav_'))
        
        try:
            logger.info(f"📂 Extracting {zip_path.name}...")
            
            # Try different password methods
            passwords_to_try = [
                self.zip_password,
                'c@ms@wbr',
                'CAMS',
                'camsonline',
                ''
            ]
            
            extracted = False
            for password in passwords_to_try:
                try:
                    if password:
                        with pyzipper.AESZipFile(zip_path) as zip_file:
                            zip_file.extractall(temp_dir, pwd=password.encode())
                    else:
                        with zipfile.ZipFile(zip_path) as zip_file:
                            zip_file.extractall(temp_dir)
                    
                    logger.info(f"✅ Successfully extracted with password: {'*' * len(password) if password else 'none'}")
                    extracted = True
                    break
                    
                except Exception as e:
                    logger.debug(f"Failed with password '{password}': {e}")
                    continue
            
            if not extracted:
                raise Exception("Could not extract ZIP file with any password")
            
            return temp_dir
            
        except Exception as e:
            # Clean up temp directory on error
            if temp_dir.exists():
                shutil.rmtree(temp_dir)
            raise e
    
    def parse_wbr1_dbf(self, dbf_path: Path) -> List[Dict[str, Any]]:
        """Parse WBR1 DBF file and extract NAV data"""
        logger.info(f"📊 Parsing WBR1 DBF: {dbf_path.name}")
        
        try:
            # Open DBF file
            table = DBF(str(dbf_path), load=True)
            
            # Get field names
            field_names = [field.name for field in table.fields]
            logger.info(f"📋 DBF fields: {', '.join(field_names)}")
            
            nav_records = []
            
            for i, record in enumerate(table):
                try:
                    # Extract NAV data based on common WBR1 field names
                    nav_record = {}
                    
                    # Try different field name variations
                    scheme_code = None
                    nav_value = None
                    nav_date = None
                    scheme_name = None
                    
                    # Scheme Code
                    for field in ['SCHEME', 'SCHEME_CODE', 'SCHEMECD', 'SCHEMECODE']:
                        if field in record and record[field]:
                            scheme_code = str(record[field]).strip()
                            break
                    
                    # NAV Value
                    for field in ['NAV', 'NAVP', 'NAV_VALUE', 'NET_ASSET_VALUE']:
                        if field in record and record[field]:
                            try:
                                nav_value = float(record[field])
                                break
                            except (ValueError, TypeError):
                                continue
                    
                    # NAV Date
                    for field in ['NAV_DATE', 'DATE', 'TRXNDATE', 'NAVDT']:
                        if field in record and record[field]:
                            try:
                                if isinstance(record[field], datetime):
                                    nav_date = record[field].date()
                                else:
                                    # Try different date formats
                                    date_str = str(record[field]).strip()
                                    for fmt in ['%Y-%m-%d', '%d-%m-%Y', '%d-%b-%Y', '%Y%m%d']:
                                        try:
                                            nav_date = datetime.strptime(date_str, fmt).date()
                                            break
                                        except ValueError:
                                            continue
                                break
                            except Exception:
                                continue
                    
                    # Scheme Name
                    for field in ['SCHEME_NAME', 'SCHEMENM', 'FUND_NAME', 'DESCRIPTION']:
                        if field in record and record[field]:
                            scheme_name = str(record[field]).strip()
                            break
                    
                    # Validate required fields
                    if not scheme_code or nav_value is None or not nav_date:
                        logger.debug(f"⚠️ Record {i+1}: Missing required fields (scheme_code: {scheme_code}, nav: {nav_value}, date: {nav_date})")
                        continue
                    
                    # Create NAV record
                    nav_record = {
                        'scheme_code': scheme_code,
                        'scheme_name': scheme_name or f"Scheme {scheme_code}",
                        'nav': nav_value,
                        'date': nav_date.isoformat(),
                        'updated_at': datetime.now().isoformat()
                    }
                    
                    nav_records.append(nav_record)
                    
                except Exception as e:
                    logger.warning(f"⚠️ Error processing record {i+1}: {e}")
                    continue
            
            logger.info(f"✅ Extracted {len(nav_records)} NAV records from {dbf_path.name}")
            return nav_records
            
        except Exception as e:
            logger.error(f"❌ Error parsing DBF {dbf_path.name}: {e}")
            return []
    
    def upload_to_supabase(self, records: List[Dict[str, Any]]) -> int:
        """Upload NAV records to Supabase with UPSERT logic"""
        logger.info(f"📤 Uploading {len(records)} records to Supabase...")
        
        if not records:
            logger.warning("📭 No records to upload")
            return 0
        
        try:
            # Process in batches
            batch_size = 500
            total_uploaded = 0
            
            for i in range(0, len(records), batch_size):
                batch = records[i:i + batch_size]
                batch_num = (i // batch_size) + 1
                total_batches = (len(records) + batch_size - 1) // batch_size
                
                logger.info(f"📊 Processing batch {batch_num}/{total_batches} ({len(batch)} records)")
                
                try:
                    # Use upsert to avoid duplicates
                    response = self.supabase_nav.table('daily_navs').upsert(
                        batch, 
                        on_conflict='scheme_code,date'
                    ).execute()
                    
                    if response.data:
                        batch_uploaded = len(response.data)
                        total_uploaded += batch_uploaded
                        logger.info(f"✅ Batch {batch_num}: Upserted {batch_uploaded} records")
                    else:
                        logger.warning(f"⚠️ Batch {batch_num}: No data returned")
                
                except Exception as e:
                    logger.error(f"❌ Batch {batch_num} failed: {e}")
                    continue
            
            logger.info(f"🎉 Total uploaded: {total_uploaded} records")
            return total_uploaded
            
        except Exception as e:
            logger.error(f"❌ Error uploading to Supabase: {e}")
            return 0
    
    def get_latest_nav_records(self, limit: int = 25) -> List[Dict[str, Any]]:
        """Get latest NAV records from Supabase"""
        try:
            response = self.supabase_nav.table('daily_navs')\
                .select('*')\
                .order('date', desc=True)\
                .order('updated_at', desc=True)\
                .limit(limit)\
                .execute()
            
            if response.data:
                return response.data
            else:
                return []
                
        except Exception as e:
            logger.error(f"❌ Error fetching latest NAV records: {e}")
            return []
    
    def display_nav_records(self, records: List[Dict[str, Any]]):
        """Display NAV records in a readable format"""
        if not records:
            print("📭 No NAV records found")
            return
        
        print(f"\n📊 LATEST {len(records)} NAV RECORDS")
        print("=" * 120)
        print(f"{'Scheme Code':<15} {'Scheme Name':<40} {'NAV':<12} {'Date':<12} {'Updated':<20}")
        print("-" * 120)
        
        for record in records:
            scheme_code = record.get('scheme_code', 'N/A')[:14]
            scheme_name = record.get('scheme_name', 'N/A')[:39]
            nav = record.get('nav', 0)
            date = record.get('date', 'N/A')
            updated = record.get('updated_at', 'N/A')[:19]
            
            print(f"{scheme_code:<15} {scheme_name:<40} {nav:<12.4f} {date:<12} {updated}")
        
        print("-" * 120)
        print(f"Total records displayed: {len(records)}")
    
    def process_wbr1_file(self, zip_path: Path) -> int:
        """Process a single WBR1 file"""
        logger.info(f"🔄 Processing WBR1 file: {zip_path.name}")
        
        temp_dir = None
        try:
            # Extract ZIP file
            temp_dir = self.extract_wbr1_zip(zip_path)
            
            # Find DBF files
            dbf_files = list(temp_dir.glob("*.dbf"))
            logger.info(f"📄 Found {len(dbf_files)} DBF files")
            
            all_records = []
            for dbf_file in dbf_files:
                records = self.parse_wbr1_dbf(dbf_file)
                all_records.extend(records)
            
            # Upload to Supabase
            uploaded_count = self.upload_to_supabase(all_records)
            
            return uploaded_count
            
        except Exception as e:
            logger.error(f"❌ Error processing {zip_path.name}: {e}")
            return 0
        finally:
            # Clean up temp directory
            if temp_dir and temp_dir.exists():
                shutil.rmtree(temp_dir)
                logger.info("🧹 Cleaned up temporary files")
    
    def run(self):
        """Run the complete WBR1 NAV processing"""
        logger.info("🚀 WBR1 NAV Parser - Starting execution")
        logger.info("=" * 60)
        
        try:
            # Find WBR1 files
            wbr1_files = self.find_wbr1_files()
            
            if not wbr1_files:
                logger.warning("📭 No WBR1 files found in input folder")
                return 0
            
            # Process each file
            total_uploaded = 0
            for wbr1_file in wbr1_files:
                uploaded = self.process_wbr1_file(wbr1_file)
                total_uploaded += uploaded
            
            logger.info(f"🎉 Total NAV records uploaded: {total_uploaded}")
            
            # Display latest records
            latest_records = self.get_latest_nav_records(25)
            self.display_nav_records(latest_records)
            
            return total_uploaded
            
        except Exception as e:
            logger.error(f"❌ Fatal error in WBR1 NAV Parser: {e}")
            return 0

def main():
    """Main execution function"""
    try:
        parser = WBR1NAVParser()
        uploaded_count = parser.run()
        
        if uploaded_count > 0:
            logger.info(f"🎉 Successfully uploaded {uploaded_count} NAV records!")
        else:
            logger.info("ℹ️ No new NAV records were uploaded")
        
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

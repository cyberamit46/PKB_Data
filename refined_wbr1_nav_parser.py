#!/usr/bin/env python3
"""
Refined CAMS WBR1 NAV Parser
Extracts specific NAV data fields and performs smart upsert to Supabase NAV database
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

class RefinedWBR1NAVParser:
    """Refined CAMS WBR1 NAV Parser with specific data mapping and smart upsert"""
    
    def __init__(self):
        """Initialize with NAV Supabase credentials"""
        # Explicitly load from Resources/.env file
        env_path = Path(__file__).parent / "Resources" / ".env"
        
        if env_path.exists():
            print(f"📁 Loading environment from: {env_path}")
            load_dotenv(dotenv_path=env_path, override=True)
        else:
            print(f"⚠️ Environment file not found: {env_path}")
        
        # Try alternative locations
        alt_paths = [
            Path(__file__).parent / "env-nav-temp.txt",
            Path(__file__).parent / ".env"
        ]
        
        for alt_path in alt_paths:
            if alt_path.exists():
                print(f"📁 Loading environment from: {alt_path}")
                load_dotenv(dotenv_path=alt_path, override=True)
                break
        
        # Initialize Supabase with NAV credentials
        self.supabase_url_nav = os.getenv('SUPABASE_URL_NAV')
        self.supabase_secret_role_key_nav = os.getenv('SUPABASE_SECRET_ROLE_KEY_NAV')
        
        # Debug: Print what we found
        print(f"🔍 SUPABASE_URL_NAV found: {'Yes' if self.supabase_url_nav else 'No'}")
        print(f"🔍 SUPABASE_SECRET_ROLE_KEY_NAV found: {'Yes' if self.supabase_secret_role_key_nav else 'No'}")
        
        if not all([self.supabase_url_nav, self.supabase_secret_role_key_nav]):
            print("\n❌ Missing required environment variables:")
            print("Current environment variables found:")
            for key, value in os.environ.items():
                if 'SUPABASE' in key.upper() or 'NAV' in key.upper():
                    masked_value = '*' * len(value) if value else 'None'
                    print(f"  {key}: {masked_value}")
            print("\nPlease set the following environment variables:")
            print("  SUPABASE_URL_NAV=your_supabase_url_nav")
            print("  SUPABASE_SECRET_ROLE_KEY_NAV=your_supabase_secret_role_key_nav")
            print("\nOr create a .env file in the Resources/ folder with these values.")
            raise ValueError("Missing required environment variables: SUPABASE_URL_NAV, SUPABASE_SECRET_ROLE_KEY_NAV")
        
        # Validate URL format
        if not self.supabase_url_nav.startswith(('http://', 'https://')):
            print(f"❌ Invalid SUPABASE_URL_NAV format: {self.supabase_url_nav}")
            print("URL must start with http:// or https://")
            raise ValueError("Invalid SUPABASE_URL_NAV format")
        
        print(f"🔗 Connecting to Supabase: {self.supabase_url_nav[:20]}...")
        self.supabase_nav = create_client(self.supabase_url_nav, self.supabase_secret_role_key_nav)
        print("✅ Successfully connected to Supabase NAV database")
        
        # CAMS ZIP password - try multiple common passwords
        self.cams_passwords = [
            'cams123',  # Correct password provided by user
            'c@ms@wbr',
            'CAMS',
            'camsonline',
            'c@ms',
            'wbr',
            'WBR',
            'password',
            ''
        ]
        
        # Input folder
        self.input_folder = Path(__file__).parent / "input"
        
        logger.info("✅ Refined WBR1 NAV Parser initialized")
    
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
        """Extract WBR1 ZIP file with password detection"""
        temp_dir = Path(tempfile.mkdtemp(prefix='wbr1_nav_'))
        
        try:
            logger.info(f"📂 Extracting {zip_path.name}...")
            
            # Check if ZIP is encrypted first
            try:
                with zipfile.ZipFile(zip_path) as zip_file:
                    if zip_file.filelist and zip_file.filelist[0].file_size > 0:
                        try:
                            zip_file.read(zip_file.filelist[0].filename)
                            logger.info("✅ ZIP file is not encrypted")
                            zip_file.extractall(temp_dir)
                            return temp_dir
                        except zipfile.BadZipFile as e:
                            if "password required" in str(e).lower() or "encrypted" in str(e).lower():
                                logger.info("🔐 ZIP file is encrypted, trying passwords...")
                            else:
                                raise e
            except Exception as e:
                logger.debug(f"ZIP check error: {e}")
            
            # Try password-protected extraction
            for password in self.cams_passwords:
                try:
                    if password:
                        logger.info(f"🔐 Trying password: {'*' * len(password)}")
                    else:
                        logger.info("🔐 Trying without password")
                    
                    with pyzipper.AESZipFile(zip_path) as zip_file:
                        zip_file.extractall(temp_dir, pwd=password.encode())
                    logger.info(f"✅ Successfully extracted with password")
                    return temp_dir
                except Exception as e:
                    logger.debug(f"Failed with password '{password}': {e}")
                    continue
            
            raise Exception("Could not extract ZIP file. Please check the CAMS ZIP password.")
            
        except Exception as e:
            # Clean up temp directory on error
            if temp_dir.exists():
                shutil.rmtree(temp_dir)
            raise e
    
    def parse_wbr1_dbf_refined(self, dbf_path: Path) -> List[Dict[str, Any]]:
        """Parse WBR1 DBF file with refined data mapping"""
        logger.info(f"📊 Parsing WBR1 DBF: {dbf_path.name}")
        
        try:
            # Open DBF file
            table = DBF(str(dbf_path), load=True)
            
            # Get field names for debugging
            field_names = [field.name for field in table.fields]
            logger.info(f"📋 DBF fields: {', '.join(field_names)}")
            
            nav_records = []
            processed_count = 0
            
            for i, record in enumerate(table):
                try:
                    # Extract specific fields based on common WBR1 field names
                    scheme_code = None
                    isin_growth = None
                    scheme_name = None
                    nav_value = None
                    nav_date = None
                    
                    # Scheme Code - try multiple field variations
                    for field in ['SCHEMECD', 'SCHEME_CODE', 'SCHEME', 'SCHEMECODE']:
                        if field in record and record[field]:
                            scheme_code = str(record[field]).strip()
                            break
                    
                    # ISIN Growth - try multiple field variations
                    for field in ['ISIN_GROWTH', 'ISIN_GROW', 'ISIN', 'ISINGROWTH', 'ISIN_G']:
                        if field in record and record[field]:
                            isin_growth = str(record[field]).strip()
                            break
                    
                    # Scheme Name - try multiple field variations
                    for field in ['SCHEMENM', 'SCHEME_NAME', 'SCHEMENAME', 'FUND_NAME', 'DESCRIPTION']:
                        if field in record and record[field]:
                            scheme_name = str(record[field]).strip()
                            break
                    
                    # NAV Value - try multiple field variations
                    for field in ['NAV', 'NAVP', 'NAV_VALUE', 'NET_ASSET_VALUE']:
                        if field in record and record[field]:
                            try:
                                nav_value = float(record[field])
                                break
                            except (ValueError, TypeError):
                                continue
                    
                    # NAV Date - try multiple field variations
                    for field in ['NAV_DT', 'NAV_DATE', 'DATE', 'TRXNDATE', 'NAVDT']:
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
                    
                    # Validation: Filter out invalid records
                    if not scheme_code:
                        logger.debug(f"⚠️ Record {i+1}: Missing scheme_code")
                        continue
                    
                    if not isin_growth:
                        logger.debug(f"⚠️ Record {i+1}: Missing isin_growth")
                        continue
                    
                    if not scheme_name or not scheme_name.strip():
                        logger.debug(f"⚠️ Record {i+1}: Missing scheme_name")
                        continue
                    
                    if nav_value is None or nav_value <= 0:
                        logger.debug(f"⚠️ Record {i+1}: Invalid NAV value: {nav_value}")
                        continue
                    
                    if not nav_date:
                        logger.debug(f"⚠️ Record {i+1}: Missing nav_date")
                        continue
                    
                    # Create refined NAV record
                    nav_record = {
                        'scheme_code': scheme_code,
                        'isin_growth': isin_growth,
                        'scheme_name': scheme_name,
                        'nav': nav_value,
                        'date': nav_date.isoformat(),
                        'updated_at': datetime.now().isoformat()
                    }
                    
                    nav_records.append(nav_record)
                    processed_count += 1
                    
                    # Log progress every 1000 records
                    if processed_count % 1000 == 0:
                        logger.info(f"🔄 Processed {processed_count} valid records so far...")
                    
                except Exception as e:
                    logger.warning(f"⚠️ Error processing record {i+1}: {e}")
                    continue
            
            logger.info(f"✅ Successfully extracted {len(nav_records)} valid NAV records from {dbf_path.name}")
            return nav_records
            
        except Exception as e:
            logger.error(f"❌ Error parsing DBF {dbf_path.name}: {e}")
            return []
    
    def smart_upsert_to_supabase(self, records: List[Dict[str, Any]]) -> int:
        """Smart upsert using isin_growth as unique conflict key"""
        logger.info(f"📤 Smart upserting {len(records)} records to Supabase...")
        
        if not records:
            logger.warning("📭 No records to upload")
            return 0
        
        try:
            # Process in batches to avoid timeouts
            batch_size = 500
            total_uploaded = 0
            
            for i in range(0, len(records), batch_size):
                batch = records[i:i + batch_size]
                batch_num = (i // batch_size) + 1
                total_batches = (len(records) + batch_size - 1) // batch_size
                
                logger.info(f"📊 Processing batch {batch_num}/{total_batches} ({len(batch)} records)")
                
                try:
                    # Smart upsert using isin_growth as conflict key
                    response = self.supabase_nav.table('daily_navs').upsert(
                        batch, 
                        on_conflict='isin_growth'  # Use isin_growth as unique key
                    ).execute()
                    
                    if response.data:
                        batch_uploaded = len(response.data)
                        total_uploaded += batch_uploaded
                        logger.info(f"✅ Batch {batch_num}: Smart upserted {batch_uploaded} records")
                    else:
                        logger.warning(f"⚠️ Batch {batch_num}: No data returned")
                
                except Exception as e:
                    logger.error(f"❌ Batch {batch_num} failed: {e}")
                    continue
            
            logger.info(f"🎉 Total smart upserted: {total_uploaded} records")
            return total_uploaded
            
        except Exception as e:
            logger.error(f"❌ Error smart upserting to Supabase: {e}")
            return 0
    
    def get_recently_updated_schemes(self, limit: int = 25) -> List[Dict[str, Any]]:
        """Get most recently updated schemes from Supabase"""
        try:
            response = self.supabase_nav.table('daily_navs')\
                .select('scheme_name, isin_growth, nav, updated_at')\
                .order('updated_at', desc=True)\
                .limit(limit)\
                .execute()
            
            if response.data:
                return response.data
            else:
                return []
                
        except Exception as e:
            logger.error(f"❌ Error fetching recently updated schemes: {e}")
            return []
    
    def display_recent_schemes(self, records: List[Dict[str, Any]]):
        """Display recently updated schemes in a readable format"""
        if not records:
            print("📭 No schemes found")
            return
        
        print(f"\n📊 TOP {len(records)} RECENTLY UPDATED SCHEMES")
        print("=" * 100)
        print(f"{'Scheme Name':<40} {'ISIN Growth':<20} {'NAV':<12} {'Last Updated':<20}")
        print("-" * 100)
        
        for record in records:
            scheme_name = record.get('scheme_name', 'N/A')[:39]
            isin_growth = record.get('isin_growth', 'N/A')[:19]
            nav = record.get('nav', 0)
            updated = record.get('updated_at', 'N/A')[:19]
            
            print(f"{scheme_name:<40} {isin_growth:<20} {nav:<12.4f} {updated}")
        
        print("-" * 100)
        print(f"Total schemes displayed: {len(records)}")
    
    def process_wbr1_file(self, zip_path: Path) -> int:
        """Process a single WBR1 file with refined logic"""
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
                records = self.parse_wbr1_dbf_refined(dbf_file)
                all_records.extend(records)
            
            # Smart upsert to Supabase
            uploaded_count = self.smart_upsert_to_supabase(all_records)
            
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
        """Run the complete refined WBR1 NAV processing"""
        logger.info("🚀 REFINED WBR1 NAV Parser - Starting execution")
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
            
            logger.info(f"🎉 Total NAV records smart upserted: {total_uploaded}")
            
            # Display recently updated schemes
            recent_schemes = self.get_recently_updated_schemes(25)
            self.display_recent_schemes(recent_schemes)
            
            return total_uploaded
            
        except Exception as e:
            logger.error(f"❌ Fatal error in refined WBR1 NAV Parser: {e}")
            return 0

def main():
    """Main execution function"""
    try:
        parser = RefinedWBR1NAVParser()
        uploaded_count = parser.run()
        
        if uploaded_count > 0:
            logger.info(f"🎉 Successfully smart upserted {uploaded_count} NAV records!")
        else:
            logger.info("ℹ️ No new NAV records were uploaded")
        
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

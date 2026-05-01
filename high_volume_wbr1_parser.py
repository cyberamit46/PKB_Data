#!/usr/bin/env python3
"""
High-Volume WBR1 NAV Parser
Optimized for 172MB CAMS WBR1 files with streaming, batching, and rate limiting
"""

import os
import sys
import tempfile
import shutil
import zipfile
import time
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from typing import List, Dict, Any, Iterator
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

class HighVolumeWBR1Parser:
    """High-Volume WBR1 NAV Parser optimized for large files"""
    
    def __init__(self):
        """Initialize with NAV Supabase credentials"""
        # Load environment from multiple sources
        env_paths = [
            Path(__file__).parent / "Resources" / ".env",
            Path(__file__).parent / "env-nav-temp.txt"
        ]
        
        for env_path in env_paths:
            if env_path.exists():
                print(f"📁 Loading environment from: {env_path}")
                load_dotenv(dotenv_path=env_path, override=True)
                break
        
        # Initialize Supabase with NAV credentials
        self.supabase_url_nav = os.getenv('SUPABASE_URL_NAV')
        self.supabase_secret_role_key_nav = os.getenv('SUPABASE_SECRET_ROLE_KEY_NAV')
        
        # Debug: Print what we found
        print(f"🔍 SUPABASE_URL_NAV found: {'Yes' if self.supabase_url_nav else 'No'}")
        print(f"🔍 SUPABASE_SECRET_ROLE_KEY_NAV found: {'Yes' if self.supabase_secret_role_key_nav else 'No'}")
        
        if not all([self.supabase_url_nav, self.supabase_secret_role_key_nav]):
            print("\n❌ Missing required environment variables:")
            print("Please set the following environment variables:")
            print("  SUPABASE_URL_NAV=your_supabase_url_nav")
            print("  SUPABASE_SECRET_ROLE_KEY_NAV=your_supabase_secret_role_key_nav")
            raise ValueError("Missing required environment variables: SUPABASE_URL_NAV, SUPABASE_SECRET_ROLE_KEY_NAV")
        
        # Validate URL format
        if not self.supabase_url_nav.startswith(('http://', 'https://')):
            print(f"❌ Invalid SUPABASE_URL_NAV format: {self.supabase_url_nav}")
            print("URL must start with http:// or https://")
            raise ValueError("Invalid SUPABASE_URL_NAV format")
        
        print(f"🔗 Connecting to Supabase: {self.supabase_url_nav[:20]}...")
        self.supabase_nav = create_client(self.supabase_url_nav, self.supabase_secret_role_key_nav)
        print("✅ Successfully connected to Supabase NAV database")
        
        # CAMS ZIP password
        self.cams_password = 'cams123'
        
        # Input folder
        self.input_folder = Path(__file__).parent / "input"
        
        # Batch settings
        self.batch_size = 500
        self.rate_limit_delay = 0.1  # 100ms between chunks
        
        # Error logging
        self.error_log_path = Path(__file__).parent / "failed_navs.log"
        
        logger.info("✅ High-Volume WBR1 NAV Parser initialized")
    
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
        """Extract WBR1 ZIP file"""
        temp_dir = Path(tempfile.mkdtemp(prefix='wbr1_hv_'))
        
        try:
            logger.info(f"📂 Extracting {zip_path.name}...")
            
            # Extract with pyzipper
            with pyzipper.AESZipFile(zip_path) as zip_file:
                zip_file.extractall(temp_dir, pwd=self.cams_password.encode())
            
            logger.info(f"✅ Successfully extracted {zip_path.name}")
            return temp_dir
            
        except Exception as e:
            # Clean up temp directory on error
            if temp_dir.exists():
                shutil.rmtree(temp_dir)
            raise e
    
    def stream_dbf_records(self, dbf_path: Path) -> Iterator[Dict[str, Any]]:
        """Stream DBF records one by one to prevent memory crashes"""
        logger.info(f"📊 Streaming DBF: {dbf_path.name}")
        
        try:
            # Open DBF file in streaming mode
            table = DBF(str(dbf_path), load=False)  # Don't load all at once
            
            # Get field names for debugging
            field_names = [field.name for field in table.fields]
            logger.info(f"📋 DBF fields: {', '.join(field_names)}")
            
            processed_count = 0
            valid_count = 0
            
            for record in table:
                processed_count += 1
                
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
                        continue
                    
                    if not isin_growth:
                        continue
                    
                    if not scheme_name or not scheme_name.strip():
                        continue
                    
                    if nav_value is None or nav_value <= 0:
                        continue
                    
                    if not nav_date:
                        continue
                    
                    # Create NAV record
                    nav_record = {
                        'scheme_code': scheme_code,
                        'isin_growth': isin_growth,
                        'scheme_name': scheme_name,
                        'nav': nav_value,
                        'date': nav_date.isoformat(),
                        'updated_at': datetime.now().isoformat()
                    }
                    
                    valid_count += 1
                    yield nav_record
                    
                    # Progress indicator every 10000 records
                    if processed_count % 10000 == 0:
                        logger.info(f"🔄 Processed {processed_count} records, {valid_count} valid so far...")
                    
                except Exception as e:
                    logger.warning(f"⚠️ Error processing record {processed_count}: {e}")
                    continue
            
            logger.info(f"✅ Streaming complete: {processed_count} total, {valid_count} valid records")
            
        except Exception as e:
            logger.error(f"❌ Error streaming DBF {dbf_path.name}: {e}")
    
    def batch_upsert_with_rate_limiting(self, records: List[Dict[str, Any]]) -> int:
        """Batch upsert with rate limiting and error handling"""
        if not records:
            return 0
        
        total_uploaded = 0
        
        # Process in batches
        for i in range(0, len(records), self.batch_size):
            batch = records[i:i + self.batch_size]
            batch_num = (i // self.batch_size) + 1
            total_batches = (len(records) + self.batch_size - 1) // self.batch_size
            
            try:
                # Progress bar
                start_row = i + 1
                end_row = min(i + self.batch_size, len(records))
                print(f"📊 Processing batch {batch_num}/{total_batches}: rows {start_row}-{end_row}...")
                
                # Smart upsert using isin_growth as conflict key
                response = self.supabase_nav.table('daily_navs').upsert(
                    batch, 
                    on_conflict='isin_growth'
                ).execute()
                
                if response.data:
                    batch_uploaded = len(response.data)
                    total_uploaded += batch_uploaded
                    print(f"✅ Batch {batch_num}: Upserted {batch_uploaded} records")
                else:
                    print(f"⚠️ Batch {batch_num}: No data returned")
                
                # Rate limiting delay
                time.sleep(self.rate_limit_delay)
                
            except Exception as e:
                # Log error and failed ISINs
                error_msg = f"❌ Batch {batch_num} failed: {e}"
                print(error_msg)
                
                # Log failed ISINs to error log
                failed_isins = [record.get('isin_growth', 'Unknown') for record in batch]
                self.log_failed_batch(batch_num, failed_isins, str(e))
                
                continue
        
        return total_uploaded
    
    def log_failed_batch(self, batch_num: int, failed_isins: List[str], error: str):
        """Log failed batch to error log file"""
        try:
            with open(self.error_log_path, 'a', encoding='utf-8') as f:
                f.write(f"\n{'='*50}\n")
                f.write(f"Batch {batch_num} failed at {datetime.now().isoformat()}\n")
                f.write(f"Error: {error}\n")
                f.write(f"Failed ISINs ({len(failed_isins)}):\n")
                for isin in failed_isins[:10]:  # Log first 10 ISINs
                    f.write(f"  - {isin}\n")
                if len(failed_isins) > 10:
                    f.write(f"  ... and {len(failed_isins) - 10} more\n")
                f.write(f"{'='*50}\n")
        except Exception as e:
            logger.error(f"❌ Error logging failed batch: {e}")
    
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
        """Process a single WBR1 file with high-volume strategy"""
        logger.info(f"🔄 Processing WBR1 file: {zip_path.name}")
        
        temp_dir = None
        try:
            # Extract ZIP file
            temp_dir = self.extract_wbr1_zip(zip_path)
            
            # Find DBF files
            dbf_files = list(temp_dir.glob("*.dbf"))
            logger.info(f"📄 Found {len(dbf_files)} DBF files")
            
            total_uploaded = 0
            for dbf_file in dbf_files:
                logger.info(f"📊 Processing DBF: {dbf_file.name}")
                
                # Stream records and collect in memory for batching
                all_records = []
                for record in self.stream_dbf_records(dbf_file):
                    all_records.append(record)
                
                logger.info(f"📈 Collected {len(all_records)} valid records")
                
                # Batch upsert with rate limiting
                uploaded = self.batch_upsert_with_rate_limiting(all_records)
                total_uploaded += uploaded
                
                logger.info(f"✅ Uploaded {uploaded} records from {dbf_file.name}")
            
            return total_uploaded
            
        except Exception as e:
            logger.error(f"❌ Error processing {zip_path.name}: {e}")
            return 0
        finally:
            # Clean up temp directory
            if temp_dir and temp_dir.exists():
                shutil.rmtree(temp_dir)
                logger.info("🧹 Cleaned up temporary files")
    
    def run(self):
        """Run the complete high-volume WBR1 NAV processing"""
        logger.info("🚀 HIGH-VOLUME WBR1 NAV Parser - Starting execution")
        logger.info("=" * 60)
        
        try:
            # Clear error log
            if self.error_log_path.exists():
                self.error_log_path.unlink()
            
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
            
            # Display recently updated schemes
            recent_schemes = self.get_recently_updated_schemes(25)
            self.display_recent_schemes(recent_schemes)
            
            # Report any failures
            if self.error_log_path.exists():
                print(f"\n⚠️ Some batches failed. Check {self.error_log_path} for details.")
            
            return total_uploaded
            
        except Exception as e:
            logger.error(f"❌ Fatal error in high-volume WBR1 NAV Parser: {e}")
            return 0

def main():
    """Main execution function"""
    try:
        parser = HighVolumeWBR1Parser()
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

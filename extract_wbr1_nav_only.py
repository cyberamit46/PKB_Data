#!/usr/bin/env python3
"""
Extract WBR1 NAV Data Only - Without database upload
For testing and previewing NAV data before setting up database
"""

import os
import sys
import tempfile
import shutil
import zipfile
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
import logging

# Core dependencies
try:
    import pyzipper
    from dbfread import DBF
except ImportError as e:
    print(f"❌ Missing dependency: {e}")
    print("Please install: pip install pyzipper dbfread")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class WBR1NAVExtractor:
    """Extract NAV data from WBR1 files for testing"""
    
    def __init__(self):
        """Initialize extractor"""
        # ZIP password
        self.zip_password = 'c@ms@wbr'
        
        # Input folder
        self.input_folder = Path(__file__).parent / "input"
        
        logger.info("✅ WBR1 NAV Extractor initialized")
    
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
            
            # Check if ZIP is encrypted
            try:
                with zipfile.ZipFile(zip_path) as zip_file:
                    if zip_file.filelist and zip_file.filelist[0].file_size > 0:
                        # Try to read first file to check if encrypted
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
            
            # Try password-protected extraction with common CAMS passwords
            passwords_to_try = [
                'c@ms@wbr',
                'CAMS',
                'camsonline',
                'c@ms',
                'wbr',
                'WBR',
                'password',
                ''
            ]
            
            for password in passwords_to_try:
                try:
                    logger.info(f"🔐 Trying password: {'*' * len(password) if password else 'none'}")
                    with pyzipper.AESZipFile(zip_path) as zip_file:
                        zip_file.extractall(temp_dir, pwd=password.encode())
                    logger.info(f"✅ Successfully extracted with password")
                    return temp_dir
                except Exception as e:
                    logger.debug(f"Failed with password '{password}': {e}")
                    continue
            
            raise Exception("Could not extract ZIP file with any password. Please check the CAMS ZIP password.")
            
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
    
    def display_nav_records(self, records: List[Dict[str, Any]], title: str = "NAV Records"):
        """Display NAV records in a readable format"""
        if not records:
            print(f"📭 No {title} found")
            return
        
        print(f"\n📊 {title} ({len(records)} records)")
        print("=" * 120)
        print(f"{'Scheme Code':<15} {'Scheme Name':<40} {'NAV':<12} {'Date':<12} {'Updated':<20}")
        print("-" * 120)
        
        for record in records[:25]:  # Show first 25 records
            scheme_code = record.get('scheme_code', 'N/A')[:14]
            scheme_name = record.get('scheme_name', 'N/A')[:39]
            nav = record.get('nav', 0)
            date = record.get('date', 'N/A')
            updated = record.get('updated_at', 'N/A')[:19]
            
            print(f"{scheme_code:<15} {scheme_name:<40} {nav:<12.4f} {date:<12} {updated}")
        
        if len(records) > 25:
            print(f"... and {len(records) - 25} more records")
        
        print("-" * 120)
        print(f"Total records: {len(records)}")
    
    def process_wbr1_file(self, zip_path: Path) -> List[Dict[str, Any]]:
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
            
            return all_records
            
        except Exception as e:
            logger.error(f"❌ Error processing {zip_path.name}: {e}")
            return []
        finally:
            # Clean up temp directory
            if temp_dir and temp_dir.exists():
                shutil.rmtree(temp_dir)
                logger.info("🧹 Cleaned up temporary files")
    
    def run(self):
        """Run the complete WBR1 NAV extraction"""
        logger.info("🚀 WBR1 NAV Extractor - Starting execution")
        logger.info("=" * 60)
        
        try:
            # Find WBR1 files
            wbr1_files = self.find_wbr1_files()
            
            if not wbr1_files:
                logger.warning("📭 No WBR1 files found in input folder")
                return []
            
            # Process each file
            all_records = []
            for wbr1_file in wbr1_files:
                records = self.process_wbr1_file(wbr1_file)
                all_records.extend(records)
            
            logger.info(f"🎉 Total NAV records extracted: {len(all_records)}")
            
            # Display records
            self.display_nav_records(all_records, "Extracted NAV Records")
            
            # Save to CSV for review
            if all_records:
                import csv
                csv_path = Path(__file__).parent / "extracted_nav_data.csv"
                with open(csv_path, 'w', newline='', encoding='utf-8') as csvfile:
                    fieldnames = ['scheme_code', 'scheme_name', 'nav', 'date', 'updated_at']
                    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                    writer.writeheader()
                    writer.writerows(all_records)
                logger.info(f"📄 Saved extracted data to: {csv_path}")
            
            return all_records
            
        except Exception as e:
            logger.error(f"❌ Fatal error in WBR1 NAV Extractor: {e}")
            return []

def main():
    """Main execution function"""
    try:
        extractor = WBR1NAVExtractor()
        records = extractor.run()
        
        if records:
            print(f"\n🎉 Successfully extracted {len(records)} NAV records!")
            print("💡 To upload to Supabase, please set the environment variables:")
            print("   SUPABASE_URL_NAV=your_supabase_url_nav")
            print("   SUPABASE_SECRET_ROLE_KEY_NAV=your_supabase_secret_role_key_nav")
        else:
            print("ℹ️ No NAV records were extracted")
        
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

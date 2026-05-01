#!/usr/bin/env python3
"""
Test WBR1 Extraction Only - Database connection not required
Extract NAV data from WBR1 file to test the extraction logic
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

class WBR1ExtractionTester:
    """Test WBR1 NAV extraction without database connection"""
    
    def __init__(self):
        """Initialize tester"""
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
        
        logger.info("✅ WBR1 Extraction Tester initialized")
    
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
        temp_dir = Path(tempfile.mkdtemp(prefix='wbr1_test_'))
        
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
            
            raise Exception("Could not extract ZIP file with any password.")
            
        except Exception as e:
            # Clean up temp directory on error
            if temp_dir.exists():
                shutil.rmtree(temp_dir)
            raise e
    
    def parse_wbr1_dbf_sample(self, dbf_path: Path, sample_size: int = 5) -> List[Dict[str, Any]]:
        """Parse WBR1 DBF file and return sample records"""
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
                if i >= sample_size:  # Only process sample size
                    break
                    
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
                    
                    # Create sample record (no validation for testing)
                    nav_record = {
                        'scheme_code': scheme_code,
                        'isin_growth': isin_growth,
                        'scheme_name': scheme_name,
                        'nav': nav_value,
                        'date': nav_date.isoformat() if nav_date else None,
                        'updated_at': datetime.now().isoformat()
                    }
                    
                    nav_records.append(nav_record)
                    processed_count += 1
                    
                except Exception as e:
                    logger.warning(f"⚠️ Error processing record {i+1}: {e}")
                    continue
            
            logger.info(f"✅ Successfully extracted {len(nav_records)} sample records from {dbf_path.name}")
            return nav_records
            
        except Exception as e:
            logger.error(f"❌ Error parsing DBF {dbf_path.name}: {e}")
            return []
    
    def display_sample_records(self, records: List[Dict[str, Any]]):
        """Display sample records in a readable format"""
        if not records:
            print("📭 No records found")
            return
        
        print(f"\n📊 SAMPLE NAV RECORDS ({len(records)} records)")
        print("=" * 100)
        print(f"{'Scheme Code':<15} {'ISIN Growth':<20} {'Scheme Name':<30} {'NAV':<12} {'Date':<12}")
        print("-" * 100)
        
        for record in records:
            scheme_code = record.get('scheme_code', 'N/A')[:14]
            isin_growth = record.get('isin_growth', 'N/A')[:19]
            scheme_name = record.get('scheme_name', 'N/A')[:29]
            nav = record.get('nav', 0)
            date = record.get('date', 'N/A')
            
            print(f"{scheme_code:<15} {isin_growth:<20} {scheme_name:<30} {nav:<12.4f} {date}")
        
        print("-" * 100)
    
    def test_extraction(self):
        """Test WBR1 extraction without database"""
        logger.info("🚀 WBR1 Extraction Tester - Starting")
        logger.info("=" * 60)
        
        try:
            # Find WBR1 files
            wbr1_files = self.find_wbr1_files()
            
            if not wbr1_files:
                logger.warning("📭 No WBR1 files found in input folder")
                return 0
            
            # Process each file
            for wbr1_file in wbr1_files:
                logger.info(f"🔄 Testing extraction from: {wbr1_file.name}")
                
                temp_dir = None
                try:
                    # Extract ZIP file
                    temp_dir = self.extract_wbr1_zip(wbr1_file)
                    
                    # Find DBF files
                    dbf_files = list(temp_dir.glob("*.dbf"))
                    logger.info(f"📄 Found {len(dbf_files)} DBF files")
                    
                    for dbf_file in dbf_files:
                        # Parse sample records
                        sample_records = self.parse_wbr1_dbf_sample(dbf_file, sample_size=10)
                        
                        if sample_records:
                            self.display_sample_records(sample_records)
                            
                            # Save sample to CSV for review
                            import csv
                            csv_path = Path(__file__).parent / "sample_nav_data.csv"
                            with open(csv_path, 'w', newline='', encoding='utf-8') as csvfile:
                                fieldnames = ['scheme_code', 'isin_growth', 'scheme_name', 'nav', 'date', 'updated_at']
                                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                                writer.writeheader()
                                writer.writerows(sample_records)
                            logger.info(f"📄 Saved sample data to: {csv_path}")
                        
                        break  # Only process first DBF for testing
                    
                except Exception as e:
                    logger.error(f"❌ Error testing {wbr1_file.name}: {e}")
                    continue
                finally:
                    # Clean up temp directory
                    if temp_dir and temp_dir.exists():
                        shutil.rmtree(temp_dir)
                        logger.info("🧹 Cleaned up temporary files")
            
            return 1
            
        except Exception as e:
            logger.error(f"❌ Fatal error in WBR1 Extraction Tester: {e}")
            return 0

def main():
    """Main execution function"""
    try:
        tester = WBR1ExtractionTester()
        result = tester.test_extraction()
        
        if result > 0:
            print(f"\n🎉 WBR1 extraction test completed successfully!")
            print("💡 To upload to Supabase, please update the environment variables:")
            print("   SUPABASE_URL_NAV=https://your-project.supabase.co")
            print("   SUPABASE_SECRET_ROLE_KEY_NAV=your_secret_key")
            print("   Then run: python refined_wbr1_nav_parser.py")
        else:
            print("ℹ️ No WBR1 files were processed")
        
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

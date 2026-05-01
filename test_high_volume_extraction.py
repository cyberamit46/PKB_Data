#!/usr/bin/env python3
"""
Test High-Volume WBR1 Extraction - Database connection not required
Test streaming, batching, and progress indicators for 172MB file
"""

import os
import sys
import tempfile
import shutil
import zipfile
import time
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Iterator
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

class HighVolumeExtractionTester:
    """Test high-volume extraction without database connection"""
    
    def __init__(self):
        """Initialize tester"""
        # CAMS ZIP password
        self.cams_password = 'cams123'
        
        # Input folder
        self.input_folder = Path(__file__).parent / "input"
        
        # Batch settings
        self.batch_size = 500
        self.rate_limit_delay = 0.1  # 100ms between chunks
        
        logger.info("✅ High-Volume Extraction Tester initialized")
    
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
        temp_dir = Path(tempfile.mkdtemp(prefix='wbr1_test_'))
        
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
    
    def simulate_batch_processing(self, records: List[Dict[str, Any]]) -> int:
        """Simulate batch processing with rate limiting"""
        if not records:
            return 0
        
        total_processed = 0
        
        # Process in batches
        for i in range(0, len(records), self.batch_size):
            batch = records[i:i + self.batch_size]
            batch_num = (i // self.batch_size) + 1
            total_batches = (len(records) + self.batch_size - 1) // self.batch_size
            
            # Progress bar
            start_row = i + 1
            end_row = min(i + self.batch_size, len(records))
            print(f"📊 Processing batch {batch_num}/{total_batches}: rows {start_row}-{end_row}...")
            
            # Simulate database upsert (in real scenario, this would be the actual upsert)
            time.sleep(0.05)  # Shorter delay for testing
            total_processed += len(batch)
            
            print(f"✅ Batch {batch_num}: Processed {len(batch)} records")
            
            # Rate limiting delay
            time.sleep(self.rate_limit_delay)
        
        return total_processed
    
    def display_sample_records(self, records: List[Dict[str, Any]], title: str = "Sample Records"):
        """Display sample records in a readable format"""
        if not records:
            print(f"📭 No {title} found")
            return
        
        print(f"\n📊 {title} ({len(records)} records)")
        print("=" * 120)
        print(f"{'Scheme Code':<15} {'ISIN Growth':<20} {'Scheme Name':<40} {'NAV':<12} {'Date':<12}")
        print("-" * 120)
        
        for record in records[:10]:  # Show first 10 records
            scheme_code = record.get('scheme_code', 'N/A')[:14]
            isin_growth = record.get('isin_growth', 'N/A')[:19]
            scheme_name = record.get('scheme_name', 'N/A')[:39]
            nav = record.get('nav', 0)
            date = record.get('date', 'N/A')
            
            print(f"{scheme_code:<15} {isin_growth:<20} {scheme_name:<40} {nav:<12.4f} {date}")
        
        if len(records) > 10:
            print(f"... and {len(records) - 10} more records")
        
        print("-" * 120)
        print(f"Total records: {len(records)}")
    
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
            
            total_processed = 0
            for dbf_file in dbf_files:
                logger.info(f"📊 Processing DBF: {dbf_file.name}")
                
                # Stream records and collect in memory for batching
                all_records = []
                for record in self.stream_dbf_records(dbf_file):
                    all_records.append(record)
                
                logger.info(f"📈 Collected {len(all_records)} valid records")
                
                # Show sample of first few records
                self.display_sample_records(all_records[:5], f"Sample from {dbf_file.name}")
                
                # Simulate batch processing
                processed = self.simulate_batch_processing(all_records)
                total_processed += processed
                
                logger.info(f"✅ Simulated processing {processed} records from {dbf_file.name}")
            
            return total_processed
            
        except Exception as e:
            logger.error(f"❌ Error processing {zip_path.name}: {e}")
            return 0
        finally:
            # Clean up temp directory
            if temp_dir and temp_dir.exists():
                shutil.rmtree(temp_dir)
                logger.info("🧹 Cleaned up temporary files")
    
    def run(self):
        """Run the complete high-volume WBR1 extraction test"""
        logger.info("🚀 HIGH-VOLUME WBR1 EXTRACTION TESTER - Starting")
        logger.info("=" * 60)
        
        try:
            # Find WBR1 files
            wbr1_files = self.find_wbr1_files()
            
            if not wbr1_files:
                logger.warning("📭 No WBR1 files found in input folder")
                return 0
            
            # Process each file
            total_processed = 0
            for wbr1_file in wbr1_files:
                processed = self.process_wbr1_file(wbr1_file)
                total_processed += processed
            
            logger.info(f"🎉 Total records simulated: {total_processed}")
            
            print(f"\n🎉 HIGH-VOLUME EXTRACTION TEST COMPLETED!")
            print(f"📊 Total records processed: {total_processed}")
            print(f"💡 To upload to Supabase, please set SUPABASE_SECRET_ROLE_KEY_NAV and run:")
            print(f"   python high_volume_wbr1_parser.py")
            
            return total_processed
            
        except Exception as e:
            logger.error(f"❌ Fatal error in high-volume extraction tester: {e}")
            return 0

def main():
    """Main execution function"""
    try:
        tester = HighVolumeExtractionTester()
        processed_count = tester.run()
        
        if processed_count > 0:
            logger.info(f"🎉 Successfully tested {processed_count} records!")
        else:
            logger.info("ℹ️ No records were processed")
        
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

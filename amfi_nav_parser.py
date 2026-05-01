#!/usr/bin/env python3
"""
AMFI NAV Parser and Uploader
Downloads daily NAV data from AMFI and uploads to Supabase
Independent of Core Ledger project
"""

import os
import sys
import requests
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv
from typing import List, Dict, Any, Optional
import logging

# Core dependencies
try:
    from supabase import create_client
except ImportError as e:
    print(f"❌ Missing dependency: {e}")
    print("Please install: pip install supabase requests pandas python-dotenv")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class AMFINAVParser:
    """AMFI NAV Parser and Uploader"""
    
    def __init__(self):
        """Initialize with NAV Supabase credentials"""
        # Load environment
        env_path = Path(__file__).parent / "Resources" / ".env"
        load_dotenv(dotenv_path=env_path)
        
        # Initialize Supabase with NAV credentials
        self.supabase_url_nav = os.getenv('SUPABASE_URL_NAV')
        self.supabase_key_nav = os.getenv('SUPABASE_KEY_NAV')
        self.supabase_secret_role_key_nav = os.getenv('SUPABASE_SECRET_ROLE_KEY_NAV')
        
        if not all([self.supabase_url_nav, self.supabase_secret_role_key_nav]):
            raise ValueError("Missing required environment variables: SUPABASE_URL_NAV, SUPABASE_SECRET_ROLE_KEY_NAV")
        
        self.supabase_nav = create_client(self.supabase_url_nav, self.supabase_secret_role_key_nav)
        
        # AMFI data source
        self.amfi_url = "https://www.amfiindia.com/spages/NAVAll.txt"
        
        logger.info("✅ AMFI NAV Parser initialized with NAV Supabase credentials")
    
    def download_amfi_data(self) -> Optional[str]:
        """Download AMFI NAV data from the official source"""
        logger.info("📥 Downloading AMFI NAV data...")
        
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
            
            response = requests.get(self.amfi_url, headers=headers, timeout=30)
            response.raise_for_status()
            
            logger.info(f"✅ Successfully downloaded AMFI data ({len(response.content)} bytes)")
            return response.text
            
        except requests.RequestException as e:
            logger.error(f"❌ Error downloading AMFI data: {e}")
            return None
    
    def parse_amfi_data(self, data: str) -> List[Dict[str, Any]]:
        """Parse AMFI NAV data with proper cleaning"""
        logger.info("🔍 Parsing AMFI NAV data...")
        
        try:
            # Split into lines and clean
            lines = data.strip().split('\n')
            
            # Skip header lines (usually first 5-6 lines)
            data_lines = []
            for i, line in enumerate(lines):
                if i < 5:  # Skip header
                    continue
                if not line.strip():  # Skip empty lines
                    continue
                if line.startswith(';'):  # Skip comment lines
                    continue
                data_lines.append(line)
            
            # Parse each line (pipe-delimited)
            parsed_records = []
            
            for line_num, line in enumerate(data_lines, 1):
                try:
                    # Split by pipe delimiter
                    parts = line.split('|')
                    
                    if len(parts) < 6:
                        logger.warning(f"⚠️ Line {line_num}: Insufficient columns ({len(parts)} parts)")
                        continue
                    
                    # Extract and clean data
                    scheme_code = parts[0].strip()
                    isin_growth = parts[1].strip() if len(parts) > 1 else None
                    isin_regular = parts[2].strip() if len(parts) > 2 else None
                    scheme_name = parts[3].strip() if len(parts) > 3 else None
                    nav_value = parts[4].strip() if len(parts) > 4 else None
                    nav_date = parts[5].strip() if len(parts) > 5 else None
                    
                    # Skip if essential fields are missing
                    if not scheme_code or not scheme_name or not nav_value or not nav_date:
                        logger.warning(f"⚠️ Line {line_num}: Missing essential fields")
                        continue
                    
                    # Clean NAV value
                    try:
                        nav_float = float(nav_value)
                    except ValueError:
                        logger.warning(f"⚠️ Line {line_num}: Invalid NAV value '{nav_value}'")
                        continue
                    
                    # Parse date (DD-MMM-YYYY format)
                    try:
                        nav_date_obj = datetime.strptime(nav_date, '%d-%b-%Y').date()
                    except ValueError:
                        logger.warning(f"⚠️ Line {line_num}: Invalid date format '{nav_date}'")
                        continue
                    
                    # Create record
                    record = {
                        'scheme_code': scheme_code,
                        'isin_growth': isin_growth if isin_growth and isin_growth != 'NA' else None,
                        'scheme_name': scheme_name,
                        'nav': nav_float,
                        'date': nav_date_obj.isoformat(),
                        'updated_at': datetime.now().isoformat()
                    }
                    
                    parsed_records.append(record)
                    
                except Exception as e:
                    logger.warning(f"⚠️ Error parsing line {line_num}: {e}")
                    continue
            
            logger.info(f"✅ Successfully parsed {len(parsed_records)} NAV records")
            return parsed_records
            
        except Exception as e:
            logger.error(f"❌ Error parsing AMFI data: {e}")
            return []
    
    def upload_to_supabase(self, records: List[Dict[str, Any]]) -> int:
        """Upload NAV records to Supabase with UPSERT logic"""
        logger.info(f"📤 Uploading {len(records)} records to Supabase...")
        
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
                    # Use upsert to avoid duplicates based on scheme_code and date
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
    
    def get_latest_nav_date(self) -> Optional[str]:
        """Get the latest NAV date in the database"""
        try:
            response = self.supabase_nav.table('daily_navs').select('date').order('date', desc=True).limit(1).execute()
            
            if response.data:
                return response.data[0]['date']
            else:
                return None
                
        except Exception as e:
            logger.error(f"❌ Error getting latest NAV date: {e}")
            return None
    
    def run(self) -> bool:
        """Run the complete AMFI NAV parsing and upload process"""
        logger.info("🚀 AMFI NAV Parser - Starting execution")
        logger.info("=" * 60)
        
        try:
            # Check latest NAV date in database
            latest_date = self.get_latest_nav_date()
            if latest_date:
                logger.info(f"📅 Latest NAV date in database: {latest_date}")
            else:
                logger.info("📅 No NAV data found in database")
            
            # Download AMFI data
            raw_data = self.download_amfi_data()
            if not raw_data:
                logger.error("❌ Failed to download AMFI data")
                return False
            
            # Parse AMFI data
            parsed_records = self.parse_amfi_data(raw_data)
            if not parsed_records:
                logger.error("❌ Failed to parse AMFI data")
                return False
            
            # Filter for new records only (if latest_date exists)
            if latest_date:
                latest_date_obj = datetime.fromisoformat(latest_date).date()
                new_records = [r for r in parsed_records if datetime.fromisoformat(r['date']).date() > latest_date_obj]
                logger.info(f"📊 Found {len(new_records)} new records since {latest_date}")
                records_to_upload = new_records
            else:
                logger.info(f"📊 Uploading all {len(parsed_records)} records (first time)")
                records_to_upload = parsed_records
            
            # Upload to Supabase
            uploaded_count = self.upload_to_supabase(records_to_upload)
            
            if uploaded_count > 0:
                logger.info(f"✅ Successfully uploaded {uploaded_count} NAV records")
                return True
            else:
                logger.warning("⚠️ No new records were uploaded")
                return True  # Still consider success if no new data
                
        except Exception as e:
            logger.error(f"❌ Fatal error in AMFI NAV Parser: {e}")
            return False

def main():
    """Main execution function"""
    try:
        parser = AMFINAVParser()
        success = parser.run()
        
        if success:
            logger.info("🎉 AMFI NAV Parser completed successfully!")
            sys.exit(0)
        else:
            logger.error("❌ AMFI NAV Parser failed!")
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

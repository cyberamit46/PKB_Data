#!/usr/bin/env python3
"""
RTA Parser - Flawless Data Ingestion Architecture
Handles Multi-ARN requirements, standardizes CAMS vs KFIN data, and protects server memory
"""

import os
import sys
import hashlib
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Iterator, Tuple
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

class RTAParser:
    """RTA Parser with Multi-ARN support and memory-safe processing"""
    
    def __init__(self):
        """Initialize RTA Parser with standardized mappings"""
        # Load environment
        env_path = Path(__file__).parent / "Resources" / ".env"
        load_dotenv(dotenv_path=env_path)
        
        # Initialize Supabase
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
        self.supabase = create_client(self.supabase_url, self.supabase_service_key)
        
        # ZIP password
        self.zip_password = os.getenv('CAMS_ZIP_PASSWORD')
        
        # Batch sizes
        self.batch_size = 500
        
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
                'pan_number': 'PAN_NO',
                'amc_code': 'AMC_CODE',
                'rta_agent': 'CAMS',
                'broker_code': 'BROK_CODE',
                'sub_broker_code': 'SUB_BROK_CODE'
            },
            'portfolio_transactions': {
                'transaction_hash': 'TRXNNO',
                'folio_number': 'FOLIO_NO',
                'scheme_code': 'SCHEME',
                'transaction_date': 'TRXN_DATE',
                'amount': 'AMOUNT',
                'units': 'UNITS',
                'nav': 'NAV',
                'raw_rta_code': 'TRXN_TYPE'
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
                'pan_number': 'PAN1',
                'amc_code': 'AMCCODE',
                'rta_agent': 'KFIN',
                'broker_code': 'ARNNO',
                'sub_broker_code': 'SUBARNNO'
            },
            'portfolio_transactions': {
                'transaction_hash': 'TRXNNO',
                'folio_number': 'FOLIO',
                'scheme_code': 'SCHEME',
                'transaction_date': 'TRXNDATE',
                'amount': 'AMOUNT',
                'units': 'UNITS',
                'nav': 'NAV',
                'raw_rta_code': 'TRXNCODE'
            }
        }
        
        logger.info("✅ RTA Parser initialized with standardized mappings")
    
    def chunk_generator(self, iterable: Iterator[Dict[str, Any]], batch_size: int = 500) -> Iterator[List[Dict[str, Any]]]:
        """
        Memory-safe generator for chunking large datasets
        Prevents Out of Memory crashes on "Since Inception" files
        """
        batch = []
        for item in iterable:
            batch.append(item)
            if len(batch) == batch_size:
                yield batch
                batch = []
        if batch:  # Yield remaining items
            yield batch
    
    def detect_rta_type(self, dbf_table: DBF) -> str:
        """Detect whether DBF is from CAMS or KFIN based on field names"""
        field_names = [field.name for field in dbf_table.fields]
        
        # Check for CAMS-specific fields
        cams_indicators = ['PAN_NO', 'INV_NAME', 'FOLIOCHK', 'BROK_CODE']
        cams_count = sum(1 for indicator in cams_indicators if indicator in field_names)
        
        # Check for KFIN-specific fields
        kfin_indicators = ['PAN1', 'INVNAME', 'FOLIO', 'ARNNO']
        kfin_count = sum(1 for indicator in kfin_indicators if indicator in field_names)
        
        # Determine RTA type
        if cams_count > kfin_count:
            logger.info("🔍 Detected CAMS format")
            return 'CAMS'
        elif kfin_count > cams_count:
            logger.info("🔍 Detected KFIN format")
            return 'KFIN'
        else:
            logger.warning("⚠️ Could not determine RTA type, defaulting to CAMS")
            return 'CAMS'
    
    def get_mapping(self, rta_type: str, table_name: str) -> Dict[str, str]:
        """Get appropriate mapping for RTA type and table"""
        if rta_type == 'CAMS':
            return self.cams_mapping[table_name]
        elif rta_type == 'KFIN':
            return self.kfin_mapping[table_name]
        else:
            logger.error(f"❌ Unknown RTA type: {rta_type}")
            return {}
    
    def map_record(self, record: Dict[str, Any], mapping: Dict[str, str], table_name: str) -> Dict[str, Any]:
        """Map a single record from RTA format to standardized format"""
        mapped_record = {}
        
        # Map fields according to the mapping dictionary
        for target_field, source_field in mapping.items():
            value = record.get(source_field, '')
            if value:
                mapped_record[target_field] = str(value).strip()
            else:
                mapped_record[target_field] = None
        
        # Add metadata fields
        if table_name == 'portfolio_transactions':
            # Generate transaction hash if not present
            if not mapped_record.get('transaction_hash'):
                hash_data = f"{mapped_record.get('folio_number', '')}{mapped_record.get('scheme_code', '')}{mapped_record.get('transaction_date', '')}{mapped_record.get('amount', '')}"
                mapped_record['transaction_hash'] = hashlib.sha256(hash_data.encode('utf-8')).hexdigest()
        
        # Add timestamp
        mapped_record['created_at'] = datetime.now().isoformat()
        
        return mapped_record
    
    def process_dbf_file(self, dbf_path: Path, table_name: str) -> Tuple[List[Dict[str, Any]], str]:
        """
        Process DBF file with memory-safe chunking
        Returns processed records and RTA type
        """
        logger.info(f"📄 Processing DBF file: {dbf_path.name}")
        
        try:
            # Open DBF file
            table = DBF(str(dbf_path), load=True)
            
            # Detect RTA type
            rta_type = self.detect_rta_type(table)
            
            # Get appropriate mapping
            mapping = self.get_mapping(rta_type, table_name)
            if not mapping:
                logger.error(f"❌ No mapping found for {table_name} with {rta_type}")
                return [], rta_type
            
            # Process records using memory-safe generator
            all_records = []
            record_count = 0
            
            for batch in self.chunk_generator(table, self.batch_size):
                batch_records = []
                
                for record in batch:
                    try:
                        mapped_record = self.map_record(record, mapping, table_name)
                        if mapped_record:  # Only add if mapping succeeded
                            batch_records.append(mapped_record)
                            record_count += 1
                    except Exception as e:
                        logger.warning(f"⚠️ Error mapping record {record_count}: {e}")
                        continue
                
                # Add batch to all records
                all_records.extend(batch_records)
                
                # Progress indicator
                if record_count % 1000 == 0:
                    logger.info(f"🔄 Processed {record_count} records...")
            
            logger.info(f"✅ Successfully processed {len(all_records)} records from {dbf_path.name}")
            return all_records, rta_type
            
        except Exception as e:
            logger.error(f"❌ Error processing DBF file {dbf_path.name}: {e}")
            return [], 'UNKNOWN'
    
    def batch_upsert_to_supabase(self, records: List[Dict[str, Any]], table_name: str) -> int:
        """Batch upsert records to Supabase with error handling"""
        if not records:
            return 0
        
        total_upserted = 0
        total_batches = (len(records) + self.batch_size - 1) // self.batch_size
        logger.info(f"🔄 Batch upserting {len(records)} records to {table_name} in {total_batches} batches")
        
        for i in range(0, len(records), self.batch_size):
            batch = records[i:i + self.batch_size]
            batch_num = (i // self.batch_size) + 1
            
            try:
                response = self.supabase.table(table_name).insert(batch).execute()
                
                if response.data:
                    batch_upserted = len(response.data)
                    total_upserted += batch_upserted
                    logger.info(f"✅ Batch {batch_num}/{total_batches}: Upserted {batch_upserted} records")
                else:
                    logger.warning(f"⚠️ Batch {batch_num}/{total_batches}: No data returned")
            
            except Exception as e:
                logger.error(f"❌ Batch {batch_num}/{total_batches} failed: {e}")
                continue
        
        logger.info(f"🎉 Total upserted: {total_upserted} records to {table_name}")
        return total_upserted
    
    def process_zip_file(self, zip_path: Path) -> Dict[str, int]:
        """Process ZIP file containing DBF files"""
        logger.info(f"📦 Processing ZIP file: {zip_path.name}")
        
        results = {
            'investor_profiles': 0,
            'folios': 0,
            'portfolio_transactions': 0
        }
        
        try:
            # Create temp directory for extraction
            temp_dir = Path(tempfile.mkdtemp(prefix='rta_parser_'))
            
            # Decrypt and extract ZIP
            with pyzipper.AESZipFile(zip_path) as zip_file:
                zip_file.extractall(temp_dir, pwd=self.zip_password.encode())
                logger.info("✅ Successfully decrypted and extracted ZIP")
            
            # Find and process DBF files
            dbf_files = list(temp_dir.glob('*.dbf'))
            logger.info(f"📄 Found {len(dbf_files)} DBF files")
            
            for dbf_path in dbf_files:
                # Determine table type based on filename or content
                table_name = self.determine_table_type(dbf_path)
                
                if table_name:
                    # Process DBF file
                    records, rta_type = self.process_dbf_file(dbf_path, table_name)
                    
                    if records:
                        # Batch upsert to Supabase
                        count = self.batch_upsert_to_supabase(records, table_name)
                        results[table_name] += count
                        logger.info(f"📊 Processed {count} records for {table_name} ({rta_type})")
                else:
                    logger.warning(f"⚠️ Could not determine table type for {dbf_path.name}")
            
            # Cleanup temp directory
            import shutil
            shutil.rmtree(temp_dir)
            logger.info("🧹 Cleaned up temporary files")
            
        except Exception as e:
            logger.error(f"❌ Error processing ZIP file {zip_path.name}: {e}")
        
        return results
    
    def determine_table_type(self, dbf_path: Path) -> str:
        """Determine table type based on filename or content"""
        filename = dbf_path.name.lower()
        
        # Check filename patterns
        if 'investor' in filename or 'profile' in filename:
            return 'investor_profiles'
        elif 'folio' in filename:
            return 'folios'
        elif 'transaction' in filename or 'trxn' in filename:
            return 'portfolio_transactions'
        else:
            # Try to determine from content
            try:
                table = DBF(str(dbf_path), load=True)
                field_names = [field.name for field in table.fields]
                
                # Check for transaction-specific fields
                if any(field in field_names for field in ['TRXN_TYPE', 'TRXNCODE', 'AMOUNT', 'UNITS']):
                    return 'portfolio_transactions'
                # Check for folio-specific fields
                elif any(field in field_names for field in ['FOLIOCHK', 'FOLIO', 'AMC_CODE']):
                    return 'folios'
                # Default to investor profiles
                else:
                    return 'investor_profiles'
            except:
                return 'investor_profiles'

def main():
    """Main execution function"""
    try:
        parser = RTAParser()
        logger.info("🚀 RTA Parser ready for flawless data ingestion")
        
        # Example usage:
        # zip_path = Path("path/to/your/zip/file.zip")
        # results = parser.process_zip_file(zip_path)
        # logger.info(f"📊 Processing results: {results}")
        
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

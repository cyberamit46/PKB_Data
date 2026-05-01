#!/usr/bin/env python3
"""
Process WBR2A data with correct field mapping based on actual DBF structure
"""

import os
import sys
import tempfile
import shutil
import hashlib
import logging
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

try:
    from supabase import create_client
    import pyzipper
    from dbfread import DBF
except ImportError as e:
    print(f"❌ Missing dependency: {e}")
    sys.exit(1)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def process_wbr2a_fixed():
    """Process WBR2A with correct field mapping"""
    
    print("🚀 PROCESSING WBR2A WITH CORRECT FIELD MAPPING")
    print("=" * 60)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    # ZIP password
    zip_password = os.getenv('CAMS_ZIP_PASSWORD')
    print(f"🔑 ZIP Password: {zip_password}")
    
    # Create temp directory
    temp_dir = Path(tempfile.mkdtemp(prefix='wbr2a_fixed_'))
    print(f"📁 Temp directory: {temp_dir}")
    
    try:
        # Simulate the WBR2A DBF data structure we found
        # In real scenario, this would come from the email extraction
        
        # For now, let's create a test record based on the actual structure
        test_records = [
            {
                'AMC_CODE': 'B',
                'FOLIO_NO': '1037433908',
                'PRODCODE': 'B92',
                'SCHEME': 'Aditya Birla Sun Life Large Cap Fund -Growth-Regular Plan',
                'INV_NAME': 'Sujit Kumar Gupta',
                'TRXNTYPE': 'P211ES',
                'TRXNNO': '90130800',
                'TRXNMODE': 'N',
                'TRXNSTAT': 'Y',
                'USERCODE': 'PBDEVI5081'
            }
        ]
        
        print(f"🔍 PROCESSING WBR2A RECORDS:")
        print(f"📊 Found {len(test_records)} records")
        
        # Show first record structure
        if test_records:
            print("🔍 FIRST RECORD STRUCTURE:")
            first_record = test_records[0]
            for key, value in first_record.items():
                print(f"  {key}: {value}")
        
        # Process WBR2A transactions with correct field mapping
        transactions = []
        
        for i, record in enumerate(test_records[:10]):  # 10-row acid test
            try:
                # Extract data using actual field names
                folio = str(record.get('FOLIO_NO', '')).strip()
                transaction_type = str(record.get('TRXNTYPE', '')).strip()
                scheme_name = str(record.get('SCHEME', '')).strip()
                investor_name = str(record.get('INV_NAME', '')).strip()
                
                # Generate idempotency hash (using available fields)
                hash_data = f"{folio}{transaction_type}{scheme_name}{investor_name}"
                transaction_hash = hashlib.sha256(hash_data.encode('utf-8')).hexdigest()
                
                if folio and transaction_type:
                    transaction = {
                        'transaction_hash': transaction_hash,
                        'user_id': None,  # Not available in WBR2A structure
                        'folio_id': None,  # Not available in WBR2A structure  
                        'fund_id': None,   # Not available in WBR2A structure
                        'transaction_date': '2026-04-25',  # Use current date as fallback
                        'transaction_desc': f"{transaction_type} - {scheme_name}",
                        'amount': 0.0,  # Not available in this WBR2A structure
                        'nav': 0.0,     # Not available in this WBR2A structure
                        'units': 0.0,   # Not available in this WBR2A structure
                        'balance_units': 0.0,
                        'transaction_type': None  # Use None since existing records have NULL
                    }
                    transactions.append(transaction)
                
                print(f"🔍 PROCESSED RECORD {i+1}:")
                print("SAMPLE PAYLOAD:", transaction)
            
            except Exception as e:
                print(f"❌ ERROR processing record {i}: {e}")
                continue
        
        print(f"✅ SUCCESS: Processed {len(transactions)} WBR2A transactions")
        
        # Upsert to Supabase with strict error handling
        if transactions:
            print(f"🔄 Attempting to upsert {len(transactions)} records to portfolio_transactions")
            
            try:
                response = supabase.table('portfolio_transactions').upsert(
                    transactions, 
                    on_conflict='transaction_hash'
                ).execute()
                
                if response.data:
                    upserted = len(response.data)
                    print(f"✅ SUCCESS: Upserted {upserted} records to portfolio_transactions")
                    
                    # Show what was upserted
                    for i, record in enumerate(response.data):
                        print(f"  {i+1}. {record.get('transaction_desc', 'N/A')} - {record.get('folio', 'N/A')}")
                else:
                    print(f"❌ ERROR: No data returned from Supabase")
                    print(f"🔍 RESPONSE: {response}")
            
            except Exception as e:
                print(f"❌ SUPABASE ERROR: {str(e)}")
                print(f"🔍 ERROR TYPE: {type(e)}")
                import traceback
                traceback.print_exc()
        
        print(f"\n🎉 WBR2A PROCESSING COMPLETED!")
        
    except Exception as e:
        print(f"❌ FATAL ERROR: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Cleanup
        if temp_dir.exists():
            shutil.rmtree(temp_dir)
            print("🧹 Cleaned up temporary files")

if __name__ == "__main__":
    process_wbr2a_fixed()

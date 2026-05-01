#!/usr/bin/env python3
"""
Debug transaction data to see what fields are actually available
"""

import os
import tempfile
from pathlib import Path
from dotenv import load_dotenv
import pyzipper
from dbfread import DBF

def debug_transaction_data():
    """Debug transaction data to see available fields"""
    
    print("🔍 DEBUGGING TRANSACTION DATA")
    print("=" * 60)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    zip_password = os.getenv('CAMS_ZIP_PASSWORD')
    
    # Create temp directory
    temp_dir = Path(tempfile.mkdtemp(prefix='debug_tx_'))
    
    try:
        # Find the transaction ZIP file from previous run
        # For now, let's create a test with the known file
        zip_filename = "1140633662024054BG2H8233530721394BMB210155328R2A.zip"
        
        # This would need to be downloaded from email again
        print("📋 To debug properly, we need to examine the actual DBF file")
        print("🔍 Let's create a simple script to check field names and sample data")
        
        # For now, let's just show what we expect
        print("\n📊 EXPECTED CAMS TRANSACTION FIELDS:")
        expected_fields = ['TRXNNO', 'FOLIO_NO', 'SCHEME', 'TRXN_DATE', 'AMOUNT', 'UNITS', 'NAV', 'TRXN_TYPE']
        for field in expected_fields:
            print(f"  - {field}")
        
        print("\n📊 ACTUAL MAPPING NEEDED:")
        print("  - transaction_hash <- TRXNNO")
        print("  - transaction_date <- TRXN_DATE")
        print("  - amount <- AMOUNT")
        print("  - units <- UNITS")
        print("  - nav <- NAV")
        print("  - transaction_type <- TRXN_TYPE")
        print("  - transaction_desc <- TRXN_TYPE")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    
    finally:
        # Cleanup
        import shutil
        shutil.rmtree(temp_dir)

if __name__ == "__main__":
    debug_transaction_data()

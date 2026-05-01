#!/usr/bin/env python3
"""
Test single record insertion to verify database works
"""

import os
import time
import hashlib
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client

def test_single_insert():
    """Test inserting a single unique record"""
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    print("🧪 TESTING SINGLE RECORD INSERTION")
    print("=" * 50)
    
    # Create a unique test record
    timestamp = str(int(time.time()))
    test_transaction = {
        'transaction_hash': hashlib.sha256(f"test_{timestamp}".encode()).hexdigest(),
        'user_id': None,
        'folio_id': None,
        'fund_id': None,
        'transaction_date': '2026-04-27',
        'transaction_desc': 'Test Transaction - Aditya Birla Test Fund',
        'amount': 100.0,
        'nav': 10.0,
        'units': 5.0,
        'balance_units': 15.0,
        'transaction_type': None
    }
    
    print(f"🔍 Test Record:")
    for key, value in test_transaction.items():
        print(f"  {key}: {value}")
    
    try:
        print("🔄 Inserting test record...")
        response = supabase.table('portfolio_transactions').insert(test_transaction).execute()
        
        if response.data:
            print(f"✅ SUCCESS: Inserted record with ID: {response.data[0]['id']}")
            print(f"📊 Transaction Hash: {test_transaction['transaction_hash']}")
        else:
            print("❌ ERROR: No data returned")
            print(f"🔍 Response: {response}")
            
    except Exception as e:
        print(f"❌ DATABASE ERROR: {e}")
        print(f"🔍 Error Type: {type(e)}")
    
    # Clean up test record
    try:
        supabase.table('portfolio_transactions').delete().eq('transaction_hash', test_transaction['transaction_hash']).execute()
        print("🧹 Test record cleaned up")
    except Exception as e:
        print(f"❌ Cleanup error: {e}")

if __name__ == "__main__":
    test_single_insert()

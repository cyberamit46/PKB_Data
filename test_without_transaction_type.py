#!/usr/bin/env python3
"""
Test transaction insertion without transaction_type field
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client

def test_without_transaction_type():
    """Test transaction insertion without transaction_type field"""
    
    print("🔍 TESTING WITHOUT TRANSACTION_TYPE FIELD")
    print("=" * 60)
    
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    supabase_url = os.getenv('SUPABASE_URL')
    api_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    
    try:
        supabase = create_client(supabase_url, api_key)
        
        # Try without transaction_type field
        test_record = {
            'transaction_hash': 'TEST_NO_TYPE',
            'transaction_date': '2026-04-28',
            'amount': 100.0,
            'units': 10.0,
            'nav': 10.0,
            'balance_units': 10.0,
            'transaction_desc': 'Test without type'
        }
        
        print(f"📋 Test record (no transaction_type): {test_record}")
        
        response = supabase.table('portfolio_transactions').insert(test_record).execute()
        
        if response.data:
            print("✅ SUCCESS: Transaction inserted without type")
            print(f"📊 Inserted record: {response.data[0]}")
            
            # Clean up
            supabase.table('portfolio_transactions').delete().eq('transaction_hash', 'TEST_NO_TYPE').execute()
            print("🧹 Test record cleaned up")
        else:
            print("❌ FAILED: No data returned")
            
    except Exception as e:
        print(f"❌ ERROR: {e}")

if __name__ == "__main__":
    test_without_transaction_type()

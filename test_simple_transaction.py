#!/usr/bin/env python3
"""
Test simple transaction insertion to understand the constraint issue
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client

def test_simple_transaction():
    """Test simple transaction insertion"""
    
    print("🔍 TESTING SIMPLE TRANSACTION INSERTION")
    print("=" * 60)
    
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    supabase_url = os.getenv('SUPABASE_URL')
    api_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    
    try:
        supabase = create_client(supabase_url, api_key)
        
        # Try the simplest possible record
        test_record = {
            'transaction_hash': 'SIMPLE_TEST',
            'transaction_date': '2026-04-28',
            'amount': 100.0,
            'units': 10.0,
            'nav': 10.0,
            'balance_units': 10.0,
            'transaction_type': 'purchase',
            'transaction_desc': 'Test'
        }
        
        print(f"📋 Test record: {test_record}")
        
        response = supabase.table('portfolio_transactions').insert(test_record).execute()
        
        if response.data:
            print("✅ SUCCESS: Simple transaction inserted")
            print(f"📊 Inserted record: {response.data[0]}")
            
            # Clean up
            supabase.table('portfolio_transactions').delete().eq('transaction_hash', 'SIMPLE_TEST').execute()
            print("🧹 Test record cleaned up")
        else:
            print("❌ FAILED: No data returned")
            
    except Exception as e:
        print(f"❌ ERROR: {e}")

if __name__ == "__main__":
    test_simple_transaction()

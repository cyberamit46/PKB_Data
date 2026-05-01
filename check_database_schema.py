#!/usr/bin/env python3
"""
Check the actual database schema constraints
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client

def check_database_schema():
    """Check the actual database schema constraints"""
    
    print("🔍 CHECKING DATABASE SCHEMA CONSTRAINTS")
    print("=" * 60)
    
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    supabase_url = os.getenv('SUPABASE_URL')
    api_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    
    try:
        supabase = create_client(supabase_url, api_key)
        
        # Try to get table information through a different approach
        # Let's try to see what the actual constraint is by looking at existing data
        response = supabase.table('portfolio_transactions').select('*').limit(1).execute()
        
        if response.data:
            record = response.data[0]
            print(f"📊 Sample record structure:")
            for key, value in record.items():
                print(f"  - {key}: {value} ({type(value).__name__})")
            
            print(f"\n🎯 Transaction type in sample record: {record.get('transaction_type')}")
        else:
            print("⚠️ No existing records found")
            
        # Try different transaction type values
        test_values = ['purchase', 'PURCHASE', 'Purchase', 'buy', 'BUY', 'Buy']
        
        for test_value in test_values:
            try:
                test_record = {
                    'transaction_hash': f'TEST_{test_value}',
                    'transaction_date': '2026-04-28',
                    'amount': 100.0,
                    'units': 10.0,
                    'nav': 10.0,
                    'balance_units': 10.0,
                    'transaction_type': test_value,
                    'transaction_desc': test_value
                }
                
                response = supabase.table('portfolio_transactions').insert(test_record).execute()
                if response.data:
                    print(f"✅ SUCCESS: '{test_value}' is allowed")
                    supabase.table('portfolio_transactions').delete().eq('transaction_hash', f'TEST_{test_value}').execute()
                else:
                    print(f"❌ FAILED: '{test_value}' is not allowed")
                    
            except Exception as e:
                print(f"❌ ERROR with '{test_value}': {e}")
                
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    check_database_schema()

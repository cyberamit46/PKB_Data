#!/usr/bin/env python3
"""
Check what transaction types are allowed in the database
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client

def check_allowed_transaction_types():
    """Check what transaction types are allowed in the database"""
    
    print("🔍 CHECKING ALLOWED TRANSACTION TYPES")
    print("=" * 60)
    
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    supabase_url = os.getenv('SUPABASE_URL')
    api_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    
    try:
        supabase = create_client(supabase_url, api_key)
        
        # Get existing transaction types
        response = supabase.table('portfolio_transactions').select('transaction_type').execute()
        
        if response.data:
            transaction_types = set()
            for record in response.data:
                if record.get('transaction_type'):
                    transaction_types.add(record['transaction_type'])
            
            print(f"✅ Found {len(transaction_types)} existing transaction types:")
            for tx_type in sorted(transaction_types):
                print(f"  - {tx_type}")
        else:
            print("⚠️ No existing transactions found")
            
        # Try to insert a test record with different transaction types
        test_types = ['purchase', 'sale', 'redemption', 'dividend', 'switch', 'bonus', 'new', 'transfer', 'buy', 'sell']
        
        for test_type in test_types:
            try:
                test_record = {
                    'transaction_hash': f'TEST_{test_type}',
                    'transaction_date': '2026-04-28',
                    'amount': 100.0,
                    'units': 10.0,
                    'nav': 10.0,
                    'balance_units': 10.0,
                    'transaction_type': test_type,
                    'transaction_desc': test_type
                }
                
                response = supabase.table('portfolio_transactions').insert(test_record).execute()
                if response.data:
                    print(f"✅ SUCCESS: '{test_type}' is allowed")
                    
                    # Clean up test record
                    supabase.table('portfolio_transactions').delete().eq('transaction_hash', f'TEST_{test_type}').execute()
                else:
                    print(f"❌ FAILED: '{test_type}' is not allowed")
                    
            except Exception as e:
                print(f"❌ ERROR with '{test_type}': {e}")
                
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    check_allowed_transaction_types()

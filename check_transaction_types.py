#!/usr/bin/env python3
"""
Check valid transaction types in portfolio_transactions table
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def check_transaction_types():
    """Check valid transaction types in portfolio_transactions table"""
    
    print("🔍 CHECKING VALID TRANSACTION TYPES")
    print("=" * 50)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    try:
        # Get all records to see what transaction types are used
        response = supabase.table('portfolio_transactions').select('transaction_type').execute()
        
        if response.data:
            # Get unique transaction types
            transaction_types = set()
            for record in response.data:
                t_type = record.get('transaction_type')
                if t_type:
                    transaction_types.add(t_type)
            
            print("✅ Found existing transaction types:")
            for t_type in sorted(transaction_types):
                if t_type:
                    print(f"  '{t_type}'")
                else:
                    print("  NULL/None")
            
            print(f"\n📊 Total unique transaction types: {len(transaction_types)}")
        else:
            print("❌ No records found")
            
            # Try to insert test records with different transaction types
            test_types = ['PURCHASE', 'REDEEM', 'SWITCH', 'DIVIDEND', 'SIP', 'STP']
            
            for test_type in test_types:
                try:
                    test_record = {
                        'transaction_hash': f'test_{test_type.lower()}',
                        'transaction_date': '2026-04-25',
                        'transaction_desc': f'Test {test_type}',
                        'amount': 0.0,
                        'nav': 0.0,
                        'units': 0.0,
                        'balance_units': 0.0,
                        'transaction_type': test_type
                    }
                    
                    response = supabase.table('portfolio_transactions').insert(test_record).execute()
                    if response.data:
                        print(f"✅ '{test_type}' is VALID")
                        
                        # Clean up test record
                        supabase.table('portfolio_transactions').delete().eq('transaction_hash', f'test_{test_type.lower()}').execute()
                    else:
                        print(f"❌ '{test_type}' failed - no data returned")
                        
                except Exception as e:
                    print(f"❌ '{test_type}' is INVALID: {e}")
    
    except Exception as e:
        print(f"❌ Error checking transaction types: {e}")

if __name__ == "__main__":
    check_transaction_types()

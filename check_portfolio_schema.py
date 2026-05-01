#!/usr/bin/env python3
"""
Check the actual schema of portfolio_transactions table
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def check_portfolio_schema():
    """Check the actual schema of portfolio_transactions table"""
    
    print("🔍 CHECKING PORTFOLIO_TRANSACTIONS SCHEMA")
    print("=" * 50)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    try:
        # Get a sample record to see the actual schema
        response = supabase.table('portfolio_transactions').select('*').limit(1).execute()
        
        if response.data:
            print("✅ Found existing records - showing schema:")
            record = response.data[0]
            print("📋 ACTUAL COLUMNS:")
            for key, value in record.items():
                print(f"  {key}: {value}")
            print(f"📊 Total columns: {len(record)}")
        else:
            print("❌ No records found")
            
            # Try to insert a minimal record to see what columns are required
            try:
                test_record = {
                    'transaction_hash': 'test_hash',
                    'transaction_date': '2026-04-25',
                    'amount': 0.0
                }
                
                response = supabase.table('portfolio_transactions').insert(test_record).execute()
                if response.data:
                    print("✅ Minimal insert successful - showing schema:")
                    record = response.data[0]
                    for key, value in record.items():
                        print(f"  {key}: {value}")
                    
                    # Clean up test record
                    supabase.table('portfolio_transactions').delete().eq('transaction_hash', 'test_hash').execute()
                    print("🧹 Test record cleaned up")
                    
            except Exception as e:
                print(f"❌ Error inserting test record: {e}")
    
    except Exception as e:
        print(f"❌ Error checking schema: {e}")

if __name__ == "__main__":
    check_portfolio_schema()

#!/usr/bin/env python3
"""
Discover the actual portfolio_transactions schema using Supabase client
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client

def discover_transaction_schema():
    """Discover the actual portfolio_transactions schema"""
    
    print("🔍 DISCOVERING TRANSACTION SCHEMA")
    print("=" * 60)
    
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    supabase_url = os.getenv('SUPABASE_URL')
    api_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    
    try:
        # Initialize Supabase client
        supabase = create_client(supabase_url, api_key)
        
        # Try to get a sample record to see the schema
        try:
            response = supabase.table('portfolio_transactions').select('*').limit(1).execute()
            
            if response.data:
                print("✅ SUCCESS: Found existing records")
                record = response.data[0]
                columns = list(record.keys())
                print("portfolio_transactions columns:", columns)
                print(f"📊 Total columns: {len(columns)}")
                print("🔗 Ready to fix transaction mapping")
                return columns
            else:
                print("⚠️ Table exists but is empty")
                
                # Try to insert a test record to see what columns are required
                print("🔄 Trying to insert test record to discover required columns...")
                
                test_record = {
                    'transaction_hash': 'TEST123',
                    'scheme_code': 'TEST',
                    'amount': 100.0,
                    'units': 10.0,
                    'nav': 10.0,
                    'transaction_date': '2026-04-28'
                }
                
                try:
                    response = supabase.table('portfolio_transactions').insert(test_record).execute()
                    if response.data:
                        print("✅ SUCCESS: Test record inserted")
                        record = response.data[0]
                        columns = list(record.keys())
                        print("portfolio_transactions columns:", columns)
                        
                        # Clean up test record
                        supabase.table('portfolio_transactions').delete().eq('transaction_hash', 'TEST123').execute()
                        print("🧹 Test record cleaned up")
                        
                        return columns
                    else:
                        print("❌ Test record insertion failed")
                except Exception as e:
                    print(f"❌ Error inserting test record: {e}")
                    print("🔍 This reveals the required columns!")
                    return None
                
        except Exception as e:
            print(f"❌ Error querying portfolio_transactions: {e}")
            return None
            
    except Exception as e:
        print(f"❌ Error initializing Supabase client: {e}")
        return None

if __name__ == "__main__":
    discover_transaction_schema()

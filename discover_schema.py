#!/usr/bin/env python3
"""
Discover the actual database schema by trying different field combinations
"""

from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def discover_database_schema():
    """Discover the actual database schema by testing field combinations"""
    
    print("=== DISCOVERING DATABASE SCHEMA ===")
    
    db_service = SupabaseService()
    
    # Test different field combinations to find the actual schema
    test_records = [
        # Test 1: Minimal record
        {
            'transaction_hash': 'test_hash_1',
            'transaction_type': 'Test',
            'amount': 0.0
        },
        # Test 2: Add more fields
        {
            'transaction_hash': 'test_hash_2',
            'transaction_type': 'Test',
            'amount': 0.0,
            'investor_name': 'Test Investor',
            'scheme_name': 'Test Scheme'
        },
        # Test 3: Add date field
        {
            'transaction_hash': 'test_hash_3',
            'transaction_type': 'Test',
            'amount': 0.0,
            'investor_name': 'Test Investor',
            'scheme_name': 'Test Scheme',
            'transaction_date': '2024-01-01'
        },
        # Test 4: Add folio field
        {
            'transaction_hash': 'test_hash_4',
            'transaction_type': 'Test',
            'amount': 0.0,
            'investor_name': 'Test Investor',
            'scheme_name': 'Test Scheme',
            'transaction_date': '2024-01-01',
            'folio': '123456'
        },
        # Test 5: Add units and nav
        {
            'transaction_hash': 'test_hash_5',
            'transaction_type': 'Test',
            'amount': 0.0,
            'investor_name': 'Test Investor',
            'scheme_name': 'Test Scheme',
            'transaction_date': '2024-01-01',
            'folio': '123456',
            'units': 0.0,
            'nav': 0.0
        }
    ]
    
    for i, record in enumerate(test_records):
        print(f"\n🧪 Test {i+1}: Trying to insert record with fields: {list(record.keys())}")
        
        try:
            response = db_service.supabase.table('portfolio_transactions').insert(record).execute()
            
            if response.data:
                print(f"✅ SUCCESS! Record inserted with ID: {response.data[0].get('id', 'N/A')}")
                print(f"   Returned record fields: {list(response.data[0].keys())}")
                
                # Clean up the test record
                try:
                    db_service.supabase.table('portfolio_transactions').delete().eq('transaction_hash', record['transaction_hash']).execute()
                    print(f"   Cleaned up test record")
                except:
                    pass
                
                # Show the actual schema
                print(f"\n📋 ACTUAL SCHEMA FIELDS FOUND:")
                for field in response.data[0].keys():
                    value = response.data[0].get(field, 'N/A')
                    print(f"   - {field}: {value}")
                
                break
            else:
                print(f"❌ No data returned")
                
        except Exception as e:
            error_msg = str(e)
            if 'Could not find' in error_msg and 'column' in error_msg:
                # Extract the missing column name
                missing_field = error_msg.split("'")[1]
                print(f"❌ Missing field: {missing_field}")
            else:
                print(f"❌ Other error: {error_msg}")
    
    # Try to query existing data to see the schema
    print(f"\n🔍 QUERYING EXISTING DATA TO SEE SCHEMA...")
    try:
        response = db_service.supabase.table('portfolio_transactions').select('*').limit(1).execute()
        
        if response.data:
            record = response.data[0]
            print(f"✅ Found existing record with schema:")
            for field, value in record.items():
                print(f"   - {field}: {value}")
        else:
            print(f"❌ No existing data found")
            
    except Exception as e:
        print(f"❌ Error querying existing data: {e}")

if __name__ == "__main__":
    discover_database_schema()

#!/usr/bin/env python3
"""
Check if there's any existing data to understand valid transaction types
"""

from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def check_existing_data():
    """Check existing data to understand valid transaction types"""
    
    print("=== CHECKING EXISTING DATA ===")
    
    db_service = SupabaseService()
    
    # Try to get any existing records
    try:
        response = db_service.supabase.table('portfolio_transactions').select('*').limit(10).execute()
        
        if response.data:
            print(f"✅ Found {len(response.data)} existing records!")
            
            # Analyze transaction types in existing data
            transaction_types = set()
            for record in response.data:
                trans_type = record.get('transaction_type', 'Unknown')
                transaction_types.add(trans_type)
                print(f"Record ID {record.get('id')}: {trans_type}")
            
            print(f"\n📋 Valid transaction types found: {list(transaction_types)}")
            
            # Show full schema
            if response.data:
                print(f"\n📋 Full schema from existing record:")
                for field, value in response.data[0].items():
                    print(f"   - {field}: {value}")
            
            return list(transaction_types)
        else:
            print(f"❌ No existing data found")
            
            # Try to insert a minimal record without transaction_type to see what happens
            print(f"\n🧪 Testing minimal record without transaction_type...")
            minimal_record = {
                'transaction_hash': 'test_minimal_no_type',
                'amount': 0.0,
                'transaction_date': '2024-01-01',
                'transaction_desc': 'Test minimal record',
                'nav': 0.0,
                'units': 0.0,
                'balance_units': 0.0
            }
            
            try:
                response = db_service.supabase.table('portfolio_transactions').insert(minimal_record).execute()
                if response.data:
                    print(f"✅ Minimal record inserted without transaction_type!")
                    print(f"   Schema: {list(response.data[0].keys())}")
                    
                    # Clean up
                    db_service.supabase.table('portfolio_transactions').delete().eq('transaction_hash', minimal_record['transaction_hash']).execute()
                else:
                    print(f"❌ Minimal record failed")
            except Exception as e:
                print(f"❌ Minimal record error: {e}")
            
            return None
    
    except Exception as e:
        print(f"❌ Error checking existing data: {e}")
        return None

if __name__ == "__main__":
    check_existing_data()

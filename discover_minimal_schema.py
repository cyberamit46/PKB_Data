#!/usr/bin/env python3
"""
Discover the minimal required schema for portfolio_transactions
"""

from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def discover_minimal_schema():
    """Discover the minimal required schema by testing field combinations"""
    
    print("=== DISCOVERING MINIMAL SCHEMA ===")
    
    db_service = SupabaseService()
    
    # Test with absolute minimum fields
    minimal_record = {
        'transaction_hash': 'test_minimal_hash',
        'transaction_type': 'Test',
        'amount': 0.0,
        'transaction_date': '2024-01-01'
    }
    
    print(f"🧪 Testing minimal record with fields: {list(minimal_record.keys())}")
    
    try:
        response = db_service.supabase.table('portfolio_transactions').insert(minimal_record).execute()
        
        if response.data:
            print(f"✅ SUCCESS! Minimal record inserted!")
            print(f"   Returned record fields: {list(response.data[0].keys())}")
            
            # Show the actual schema
            print(f"\n📋 ACTUAL SCHEMA FIELDS:")
            for field, value in response.data[0].items():
                print(f"   - {field}: {value}")
            
            # Clean up
            db_service.supabase.table('portfolio_transactions').delete().eq('transaction_hash', minimal_record['transaction_hash']).execute()
            print(f"   Test record cleaned up")
            
            return response.data[0].keys()
        else:
            print(f"❌ No data returned")
            
    except Exception as e:
        print(f"❌ Error: {e}")
        
        # Try with different field combinations based on the error
        if 'null value in column' in str(e):
            print(f"🔍 Trying to identify missing required fields...")
            
            # Try adding common fields one by one
            base_fields = {
                'transaction_hash': 'test_hash_2',
                'transaction_type': 'Test',
                'amount': 0.0,
                'transaction_date': '2024-01-01'
            }
            
            additional_fields = [
                ('nav', 0.0),
                ('units', 0.0),
                ('scheme_name', 'Test Scheme'),
                ('investor_name', 'Test Investor'),
                ('folio', '123456'),
                ('rta_ref_number', 'RTA123'),
                ('status', 'Active'),
                ('narration', 'Test narration')
            ]
            
            for field_name, field_value in additional_fields:
                test_record = base_fields.copy()
                test_record[field_name] = field_value
                
                print(f"🧪 Testing with additional field '{field_name}'...")
                try:
                    response = db_service.supabase.table('portfolio_transactions').insert(test_record).execute()
                    
                    if response.data:
                        print(f"✅ SUCCESS! Field '{field_name}' worked!")
                        print(f"   Schema fields: {list(response.data[0].keys())}")
                        
                        # Clean up
                        db_service.supabase.table('portfolio_transactions').delete().eq('transaction_hash', test_record['transaction_hash']).execute()
                        
                        return response.data[0].keys()
                    else:
                        print(f"❌ Field '{field_name}' didn't work")
                        
                except Exception as e2:
                    print(f"❌ Field '{field_name}' error: {e2}")
                    continue
    
    return None

if __name__ == "__main__":
    discover_minimal_schema()

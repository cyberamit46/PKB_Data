#!/usr/bin/env python3
"""
Discover valid transaction types for portfolio_transactions table
"""

from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def discover_transaction_types():
    """Discover valid transaction types by testing different values"""
    
    print("=== DISCOVERING VALID TRANSACTION TYPES ===")
    
    db_service = SupabaseService()
    
    # Test different transaction types
    transaction_types = [
        'Purchase', 'Redemption', 'Switch', 'System', 'STP', 'SWP', 
        'Dividend', 'Bonus', 'Split', 'Merge', 'Systematic Investment',
        'Systematic Withdrawal', 'Growth', 'Dividend Payout', 'Dividend Reinvestment',
        'BUY', 'SELL', 'HOLDING', 'STATIC', 'SYSTEMATIC'
    ]
    
    base_record = {
        'transaction_hash': 'test_type_hash',
        'amount': 0.0,
        'transaction_date': '2024-01-01',
        'transaction_desc': 'Test transaction type validation',
        'nav': 0.0,
        'units': 0.0,
        'balance_units': 0.0
    }
    
    for trans_type in transaction_types:
        test_record = base_record.copy()
        test_record['transaction_hash'] = f'test_{trans_type.lower()}_hash'
        test_record['transaction_type'] = trans_type
        
        print(f"\n🧪 Testing transaction type: '{trans_type}'")
        
        try:
            response = db_service.supabase.table('portfolio_transactions').insert(test_record).execute()
            
            if response.data:
                print(f"✅ SUCCESS! Transaction type '{trans_type}' is valid!")
                print(f"   Record ID: {response.data[0].get('id', 'N/A')}")
                
                # Clean up test record
                db_service.supabase.table('portfolio_transactions').delete().eq('transaction_hash', test_record['transaction_hash']).execute()
                print(f"   Test record cleaned up")
                
                # If we found a valid type, let's use it for our data
                print(f"\n📋 USING '{trans_type}' FOR STATIC RECORDS")
                return trans_type
            else:
                print(f"❌ No data returned for '{trans_type}'")
                
        except Exception as e:
            error_msg = str(e)
            if 'check constraint' in error_msg:
                print(f"❌ Transaction type '{trans_type}' violates check constraint")
            else:
                print(f"❌ Transaction type '{trans_type}' error: {error_msg}")
    
    print(f"\n❌ No valid transaction types found!")
    return None

if __name__ == "__main__":
    discover_transaction_types()

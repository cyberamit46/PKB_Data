#!/usr/bin/env python3
"""
Check database schema to understand correct column names
"""

from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def check_database_schema():
    """Check the actual database schema"""
    
    print("=== CHECKING DATABASE SCHEMA ===")
    
    db_service = SupabaseService()
    
    try:
        # Try to get table information
        print("🔍 CHECKING PORTFOLIO_TRANSACTIONS TABLE...")
        
        # Try a simple query to see what columns exist
        response = db_service.supabase.table('portfolio_transactions')\
            .select('*')\
            .limit(1)\
            .execute()
        
        if response.data:
            # Get column names from first record
            columns = list(response.data[0].keys())
            print(f"✅ Found columns in portfolio_transactions:")
            for col in columns:
                print(f"   - {col}")
        else:
            print("❌ No data in portfolio_transactions table")
            
            # Try to get table info via a different approach
            try:
                # Try to insert a test record to see what columns are expected
                test_record = {}
                test_response = db_service.supabase.table('portfolio_transactions').insert(test_record).execute()
                print("Test insert response:", test_response)
            except Exception as e:
                print(f"Test insert error: {e}")
        
        # Check portfolio_holdings table as well
        print("\n🔍 CHECKING PORTFOLIO_HOLDINGS TABLE...")
        
        response = db_service.supabase.table('portfolio_holdings')\
            .select('*')\
            .limit(1)\
            .execute()
        
        if response.data:
            columns = list(response.data[0].keys())
            print(f"✅ Found columns in portfolio_holdings:")
            for col in columns:
                print(f"   - {col}")
        else:
            print("❌ No data in portfolio_holdings table")
        
        # Check email_sync_log table
        print("\n🔍 CHECKING EMAIL_SYNC_LOG TABLE...")
        
        response = db_service.supabase.table('email_sync_log')\
            .select('*')\
            .limit(1)\
            .execute()
        
        if response.data:
            columns = list(response.data[0].keys())
            print(f"✅ Found columns in email_sync_log:")
            for col in columns:
                print(f"   - {col}")
        else:
            print("❌ No data in email_sync_log table")
            
    except Exception as e:
        print(f"Error checking schema: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_database_schema()

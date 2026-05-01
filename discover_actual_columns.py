#!/usr/bin/env python3
"""
Discover actual columns by creating test records and retrieving them
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def discover_actual_columns():
    """Discover actual columns by creating test records"""
    
    print("🔍 DISCOVERING ACTUAL COLUMNS")
    print("=" * 60)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    try:
        # Test investor_profiles table
        print("\n📋 DISCOVERING investor_profiles COLUMNS:")
        
        # Create a test record to see what columns exist
        test_record = {
            'user_id': 'TEST_USER',
            'pan_number': 'TEST123456',
            'investor_name': 'Test Investor',
            'created_at': '2026-04-27T13:00:00Z'
        }
        
        try:
            response = supabase.table('investor_profiles').insert(test_record).execute()
            if response.data:
                print(f"✅ SUCCESS: Created test record")
                record = response.data[0]
                print(f"📊 investor_profiles columns: {list(record.keys())}")
                
                # Delete the test record
                supabase.table('investor_profiles').delete().eq('user_id', 'TEST_USER').execute()
                print("🧹 Test record deleted")
            else:
                print("❌ ERROR: Could not create test record")
        except Exception as e:
            print(f"❌ ERROR: {e}")
        
        # Test folios table
        print("\n📋 DISCOVERING folios COLUMNS:")
        
        # Create a test record to see what columns exist
        test_folio = {
            'user_id': 'TEST_USER',
            'folio_number': 'TEST123456',
            'pan_number': 'TEST123456',
            'investor_name': 'Test Investor',
            'created_at': '2026-04-27T13:00:00Z'
        }
        
        try:
            response = supabase.table('folios').insert(test_folio).execute()
            if response.data:
                print(f"✅ SUCCESS: Created test folio")
                record = response.data[0]
                print(f"📊 folios columns: {list(record.keys())}")
                
                # Delete the test record
                supabase.table('folios').delete().eq('user_id', 'TEST_USER').execute()
                print("🧹 Test record deleted")
            else:
                print("❌ ERROR: Could not create test folio")
        except Exception as e:
            print(f"❌ ERROR: {e}")
        
        print(f"\n🔗 CONCLUSION:")
        print("✅ Now we know exact column names")
        print("📊 Ready to update WBR4 processor with correct schema")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    discover_actual_columns()

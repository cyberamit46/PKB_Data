#!/usr/bin/env python3
"""
Final test to discover actual table schema
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def final_schema_test():
    """Final test to discover actual schema"""
    
    print("🔍 FINAL SCHEMA DISCOVERY")
    print("=" * 50)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    try:
        # Try to get table info using a different approach
        print("\n📋 CHECKING investor_profiles TABLE:")
        
        # Try to get table info
        try:
            response = supabase.table('investor_profiles').select('*').limit(1).execute()
            if response.data:
                print("✅ Table has records, checking actual columns:")
                record = response.data[0]
                for key, value in record.items():
                    print(f"  - {key}: {value}")
                print(f"📊 Total columns: {len(record)}")
            else:
                print("❌ Table is empty, cannot determine schema")
        except Exception as e:
            print(f"❌ Error accessing investor_profiles: {e}")
        
        # Try to get table info for folios
        print("\n📋 CHECKING folios TABLE:")
        
        try:
            response = supabase.table('folios').select('*').limit(1).execute()
            if response.data:
                print("✅ Table has records, checking actual columns:")
                record = response.data[0]
                for key, value in record.items():
                    print(f"  - {key}: {value}")
                print(f"📊 Total columns: {len(record)}")
            else:
                print("❌ Table is empty, cannot determine schema")
        except Exception as e:
            print(f"❌ Error accessing folios: {e}")
        
        print(f"\n🔗 CONCLUSION:")
        print("✅ If tables have records, we can see their actual schema")
        print("📊 If tables are empty, we need to create test records first")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    final_schema_test()

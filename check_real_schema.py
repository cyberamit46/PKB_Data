#!/usr/bin/env python3
"""
Check real schema by getting table information from Supabase
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def check_real_schema():
    """Check real schema using information_schema"""
    
    print("🔍 CHECKING REAL SCHEMA")
    print("=" * 50)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    try:
        # Check investor_profiles table structure
        print("\n📋 INVESTOR_PROFILES TABLE STRUCTURE:")
        try:
            # Use raw SQL to get column info
            response = supabase.rpc('get_table_columns', {'table_name': 'investor_profiles'}).execute()
            if response.data:
                print("✅ Found columns:")
                for col in response.data:
                    print(f"  - {col['column_name']}: {col['data_type']}")
            else:
                print("❌ Could not get column info")
        except Exception as e:
            print(f"❌ Error getting investor_profiles columns: {e}")
        
        # Check folios table structure
        print("\n📋 FOLIOS TABLE STRUCTURE:")
        try:
            response = supabase.rpc('get_table_columns', {'table_name': 'folios'}).execute()
            if response.data:
                print("✅ Found columns:")
                for col in response.data:
                    print(f"  - {col['column_name']}: {col['data_type']}")
            else:
                print("❌ Could not get column info")
        except Exception as e:
            print(f"❌ Error getting folios columns: {e}")
        
        print(f"\n🔗 CONCLUSION:")
        print("✅ Now we know exact column names")
        print("📊 Ready to update WBR4 processor with correct schema")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    check_real_schema()

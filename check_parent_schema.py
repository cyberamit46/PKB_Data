#!/usr/bin/env python3
"""
Check actual schema of investor_profiles and folios tables
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def check_parent_schema():
    """Check actual schema of parent tables"""
    
    print("🔍 CHECKING PARENT TABLE SCHEMA")
    print("=" * 50)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    try:
        # Check investor_profiles schema
        print("\n📋 INVESTOR_PROFILES TABLE:")
        try:
            response = supabase.table('investor_profiles').select('*').limit(1).execute()
            if response.data:
                record = response.data[0]
                print("✅ Found existing record - showing schema:")
                for key, value in record.items():
                    print(f"  {key}: {value}")
                print(f"📊 Total columns: {len(record)}")
            else:
                print("❌ No records found")
        except Exception as e:
            print(f"❌ Error checking investor_profiles: {e}")
        
        # Check folios schema
        print("\n📋 FOLIOS TABLE:")
        try:
            response = supabase.table('folios').select('*').limit(1).execute()
            if response.data:
                record = response.data[0]
                print("✅ Found existing record - showing schema:")
                for key, value in record.items():
                    print(f"  {key}: {value}")
                print(f"📊 Total columns: {len(record)}")
            else:
                print("❌ No records found")
        except Exception as e:
            print(f"❌ Error checking folios: {e}")
        
        print(f"\n🔗 NEXT STEPS:")
        print("1. Update WBR4 processor to use correct column names")
        print("2. Test with actual schema to ensure successful insertion")
        print("3. Run WBR4 processor to populate parent tables")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    check_parent_schema()

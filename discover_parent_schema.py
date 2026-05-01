#!/usr/bin/env python3
"""
Discover actual schema of parent tables by checking what columns exist
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def discover_parent_schema():
    """Discover actual schema of parent tables"""
    
    print("🔍 DISCOVERING PARENT TABLE SCHEMA")
    print("=" * 60)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    try:
        # Try to discover investor_profiles schema
        print("\n📋 DISCOVERING INVESTOR_PROFILES SCHEMA:")
        
        # Test common column names
        test_columns = [
            'pan_number', 'investor_name', 'email', 'mobile_number', 
            'name', 'full_name', 'contact_email', 'contact_phone',
            'address', 'city', 'state', 'pincode', 'country'
        ]
        
        for col in test_columns:
            try:
                response = supabase.table('investor_profiles').select(col).limit(1).execute()
                if response.data:
                    print(f"✅ Column '{col}' EXISTS")
                else:
                    print(f"❌ Column '{col}' does not exist or is empty")
            except Exception as e:
                print(f"❌ Column '{col}' ERROR: {e}")
        
        # Try to discover folios schema
        print("\n📋 DISCOVERING FOLIOS SCHEMA:")
        
        folio_columns = [
            'folio_number', 'pan_number', 'investor_name', 'amc_code',
            'folio_id', 'investor_id', 'fund_code', 'scheme_code',
            'created_date', 'balance_amount', 'units_held'
        ]
        
        for col in folio_columns:
            try:
                response = supabase.table('folios').select(col).limit(1).execute()
                if response.data:
                    print(f"✅ Column '{col}' EXISTS")
                else:
                    print(f"❌ Column '{col}' does not exist or is empty")
            except Exception as e:
                print(f"❌ Column '{col}' ERROR: {e}")
        
        print(f"\n🔗 NEXT STEPS:")
        print("1. Use only existing columns in WBR4 processor")
        print("2. Map WBR4 fields to discovered schema")
        print("3. Test insertion with correct column names")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    discover_parent_schema()

#!/usr/bin/env python3
"""
Get schema information using information_schema
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_schema_info():
    """Get schema information from information_schema"""
    
    print("🔍 GETTING SCHEMA FROM INFORMATION_SCHEMA")
    print("=" * 60)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    try:
        # Query information_schema for investor_profiles
        print("\n📋 INVESTOR_PROFILES COLUMNS:")
        query = """
        SELECT column_name, data_type, is_nullable, column_default
        FROM information_schema.columns 
        WHERE table_name = 'investor_profiles' 
        AND table_schema = 'public'
        ORDER BY ordinal_position
        """
        
        response = supabase.rpc('execute_sql', {'sql': query}).execute()
        if response.data:
            print("✅ Found columns:")
            for col in response.data:
                print(f"  - {col['column_name']}: {col['data_type']} (nullable: {col['is_nullable']})")
        else:
            print("❌ No columns found")
        
        # Query information_schema for folios
        print("\n📋 FOLIOS COLUMNS:")
        query = """
        SELECT column_name, data_type, is_nullable, column_default
        FROM information_schema.columns 
        WHERE table_name = 'folios' 
        AND table_schema = 'public'
        ORDER BY ordinal_position
        """
        
        response = supabase.rpc('execute_sql', {'sql': query}).execute()
        if response.data:
            print("✅ Found columns:")
            for col in response.data:
                print(f"  - {col['column_name']}: {col['data_type']} (nullable: {col['is_nullable']})")
        else:
            print("❌ No columns found")
        
        print(f"\n🔗 CONCLUSION:")
        print("✅ Now we have exact column names from information_schema")
        print("📊 Ready to update WBR4 processor with correct schema")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    get_schema_info()

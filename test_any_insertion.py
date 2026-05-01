#!/usr/bin/env python3
"""
Test if we can insert ANY record into parent tables
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_any_insertion():
    """Test inserting minimal records"""
    
    print("🧪 TESTING MINIMAL INSERTION")
    print("=" * 50)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    try:
        # Test 1: Try empty record for investor_profiles
        print("\n📋 TEST 1: Empty investor_profiles record")
        try:
            response = supabase.table('investor_profiles').insert({}).execute()
            if response.data:
                print(f"✅ SUCCESS: Empty record inserted")
                print(f"📊 Record: {response.data[0]}")
                # Get the record back to see schema
                get_response = supabase.table('investor_profiles').select('*').eq('id', response.data[0]['id']).execute()
                if get_response.data:
                    print(f"📊 Full record with all columns: {get_response.data[0]}")
            else:
                print("❌ ERROR: No data returned")
        except Exception as e:
            print(f"❌ ERROR: {e}")
        
        # Test 2: Try empty record for folios
        print("\n📋 TEST 2: Empty folios record")
        try:
            response = supabase.table('folios').insert({}).execute()
            if response.data:
                print(f"✅ SUCCESS: Empty record inserted")
                print(f"📊 Record: {response.data[0]}")
                # Get the record back to see schema
                get_response = supabase.table('folios').select('*').eq('id', response.data[0]['id']).execute()
                if get_response.data:
                    print(f"📊 Full record with all columns: {get_response.data[0]}")
            else:
                print("❌ ERROR: No data returned")
        except Exception as e:
            print(f"❌ ERROR: {e}")
        
        print(f"\n🔗 CONCLUSION:")
        print("✅ If empty records work, we can see the actual schema")
        print("📊 Ready to update WBR4 processor with correct column names")
        
    except Exception as e:
        print(f"❌ FATAL ERROR: {e}")

if __name__ == "__main__":
    test_any_insertion()

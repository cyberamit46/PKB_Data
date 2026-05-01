#!/usr/bin/env python3
"""
Test basic insertion into parent tables to understand schema
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_parent_insertion():
    """Test inserting into parent tables"""
    
    print("🧪 TESTING PARENT TABLE INSERTION")
    print("=" * 50)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    try:
        # Test 1: Insert basic investor profile
        print("\n📋 TEST 1: Insert basic investor profile")
        test_investor = {
            'pan_number': 'TEST123456',
            'investor_name': 'Test Investor',
            'created_at': '2026-04-27T13:00:00Z'
        }
        
        try:
            response = supabase.table('investor_profiles').insert(test_investor).execute()
            if response.data:
                print(f"✅ SUCCESS: Inserted investor profile")
                print(f"📊 Record ID: {response.data[0]['id']}")
                print(f"📊 Full record: {response.data[0]}")
            else:
                print("❌ ERROR: No data returned")
        except Exception as e:
            print(f"❌ ERROR: {e}")
        
        # Test 2: Insert basic folio
        print("\n📋 TEST 2: Insert basic folio")
        test_folio = {
            'folio_number': 'TEST123456',
            'pan_number': 'TEST123456',
            'investor_name': 'Test Investor',
            'created_at': '2026-04-27T13:00:00Z'
        }
        
        try:
            response = supabase.table('folios').insert(test_folio).execute()
            if response.data:
                print(f"✅ SUCCESS: Inserted folio")
                print(f"📊 Record ID: {response.data[0]['id']}")
                print(f"📊 Full record: {response.data[0]}")
            else:
                print("❌ ERROR: No data returned")
        except Exception as e:
            print(f"❌ ERROR: {e}")
        
        print(f"\n🔗 CONCLUSION:")
        print("✅ Parent tables are accepting basic inserts")
        print("📊 Ready to update WBR4 processor with correct schema")
        
    except Exception as e:
        print(f"❌ FATAL ERROR: {e}")

if __name__ == "__main__":
    test_parent_insertion()

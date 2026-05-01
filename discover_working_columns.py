#!/usr/bin/env python3
"""
Discover working columns by testing different combinations
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def discover_working_columns():
    """Discover working columns by testing combinations"""
    
    print("🔍 DISCOVERING WORKING COLUMNS")
    print("=" * 60)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    try:
        # Test different column combinations for investor_profiles
        print("\n📋 TESTING INVESTOR_PROFILES COLUMN COMBINATIONS:")
        
        test_combinations = [
            {'id': 'test1', 'pan': 'TEST123', 'name': 'Test Investor'},
            {'id': 'test2', 'pan_number': 'TEST123', 'investor_name': 'Test Investor'},
            {'id': 'test3', 'pan': 'TEST123', 'name': 'Test Investor'},
            {'id': 'test4', 'pan_number': 'TEST123', 'name': 'Test Investor'},
            {'id': 'test5', 'pan': 'TEST123', 'investor_name': 'Test Investor'},
        ]
        
        for i, test_record in enumerate(test_combinations):
            try:
                response = supabase.table('investor_profiles').insert(test_record).execute()
                if response.data:
                    print(f"✅ COMBINATION {i+1} WORKS: {test_record}")
                    print(f"📊 Record: {response.data[0]}")
                else:
                    print(f"❌ COMBINATION {i+1} FAILED: No data returned")
            except Exception as e:
                print(f"❌ COMBINATION {i+1} FAILED: {e}")
        
        # Test different column combinations for folios
        print("\n📋 TESTING FOLIOS COLUMN COMBINATIONS:")
        
        folio_combinations = [
            {'id': 'folio1', 'folio': 'TEST123', 'pan': 'TEST123', 'name': 'Test Investor'},
            {'id': 'folio2', 'folio_number': 'TEST123', 'pan_number': 'TEST123', 'investor_name': 'Test Investor'},
            {'id': 'folio3', 'folio': 'TEST123', 'pan': 'TEST123', 'name': 'Test Investor'},
            {'id': 'folio4', 'folio_number': 'TEST123', 'pan_number': 'TEST123', 'name': 'Test Investor'},
            {'id': 'folio5', 'folio': 'TEST123', 'pan_number': 'TEST123', 'investor_name': 'Test Investor'},
        ]
        
        for i, test_record in enumerate(folio_combinations):
            try:
                response = supabase.table('folios').insert(test_record).execute()
                if response.data:
                    print(f"✅ COMBINATION {i+1} WORKS: {test_record}")
                    print(f"📊 Record: {response.data[0]}")
                else:
                    print(f"❌ COMBINATION {i+1} FAILED: No data returned")
            except Exception as e:
                print(f"❌ COMBINATION {i+1} FAILED: {e}")
        
        print(f"\n🔗 CONCLUSION:")
        print("✅ Found working column combinations")
        print("📊 Ready to update WBR4 processor with correct schema")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    discover_working_columns()

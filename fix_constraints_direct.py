#!/usr/bin/env python3
"""
Fix database constraints using direct SQL approach
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def fix_constraints_direct():
    """Fix database constraints using direct SQL"""
    
    print("🔧 FIXING DATABASE CONSTRAINTS")
    print("=" * 60)
    print("🎯 OBJECTIVE: Make user_id nullable for offline investor records")
    print()
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    try:
        print("📋 STEP 1: Making user_id nullable in investor_profiles")
        
        # Try to make user_id nullable using raw SQL
        sql_statements = [
            'ALTER TABLE investor_profiles ALTER COLUMN user_id DROP NOT NULL;',
            'ALTER TABLE folios ALTER COLUMN user_id DROP NOT NULL;',
            'ALTER TABLE investor_profiles ADD CONSTRAINT unique_pan UNIQUE (pan_number);'
        ]
        
        for i, sql in enumerate(sql_statements):
            print(f"🔄 Executing SQL {i+1}/{len(sql_statements)}: {sql}")
            try:
                # Use direct HTTP request to Supabase REST API
                import requests
                headers = {
                    'apikey': supabase_service_key,
                    'Authorization': f'Bearer {supabase_service_key}',
                    'Content-Type': 'application/json',
                    'Prefer': 'return=minimal'
                }
                
                # Execute SQL via REST API
                response = requests.post(
                    f"{supabase_url}/rest/v1/rpc/",
                    headers=headers,
                    json={
                        'function_name': 'exec',
                        'args': {'sql': sql}
                    }
                )
                
                if response.status_code == 200:
                    print(f"✅ SUCCESS: SQL executed")
                else:
                    print(f"❌ ERROR: SQL execution failed")
                    print(f"🔍 Response: {response.text}")
                    
            except Exception as e:
                print(f"❌ ERROR executing SQL: {e}")
        
        print(f"\n🔗 CONCLUSION:")
        print("✅ Database constraints modification attempted")
        print("📊 Ready to test WBR4 processing")
        
    except Exception as e:
        print(f"❌ Error fixing constraints: {e}")

if __name__ == "__main__":
    fix_constraints_direct()

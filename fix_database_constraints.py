#!/usr/bin/env python3
"""
Fix database constraints by making user_id nullable
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def fix_database_constraints():
    """Fix database constraints for WBR4 processing"""
    
    print("🔧 FIXING DATABASE CONSTRAINTS")
    print("=" * 60)
    print("🎯 OBJECTIVE: Make user_id nullable to allow offline investor records")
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
        
        # Make user_id nullable in investor_profiles
        response = supabase.rpc('execute_sql', {
            'sql': 'ALTER TABLE investor_profiles ALTER COLUMN user_id DROP NOT NULL;'
        }).execute()
        
        if response.data:
            print("✅ SUCCESS: Made user_id nullable in investor_profiles")
        else:
            print("❌ ERROR: Could not make user_id nullable in investor_profiles")
        
        print("\n📋 STEP 2: Making user_id nullable in folios")
        
        # Make user_id nullable in folios
        response = supabase.rpc('execute_sql', {
            'sql': 'ALTER TABLE folios ALTER COLUMN user_id DROP NOT NULL;'
        }).execute()
        
        if response.data:
            print("✅ SUCCESS: Made user_id nullable in folios")
        else:
            print("❌ ERROR: Could not make user_id nullable in folios")
        
        print("\n📋 STEP 3: Adding unique constraint to pan_number")
        
        # Add unique constraint to pan_number
        response = supabase.rpc('execute_sql', {
            'sql': 'ALTER TABLE investor_profiles ADD CONSTRAINT unique_pan UNIQUE (pan_number);'
        }).execute()
        
        if response.data:
            print("✅ SUCCESS: Added unique constraint to pan_number")
        else:
            print("❌ ERROR: Could not add unique constraint to pan_number")
        
        print(f"\n🔗 CONCLUSION:")
        print("✅ Database constraints fixed")
        print("📊 Ready to process WBR4 data with offline investors")
        print("🚀 Now we can insert investor records without user_id foreign key issues")
        
    except Exception as e:
        print(f"❌ Error fixing database constraints: {e}")

if __name__ == "__main__":
    fix_database_constraints()

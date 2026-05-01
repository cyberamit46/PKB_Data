#!/usr/bin/env python3
"""
Fix database schema - drop incorrect table and create correct mf_nav_history
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def fix_database_schema():
    """Fix database schema issues"""
    
    print("🔧 FIXING DATABASE SCHEMA")
    print("=" * 50)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase with service role key
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    
    if not supabase_url or not supabase_service_key:
        print("❌ Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY")
        return False
    
    supabase = create_client(supabase_url, supabase_service_key)
    logger.info("✅ Connected to Supabase with service role key")
    
    # SQL to fix schema
    fix_schema_sql = """
    -- Drop incorrect table if it exists
    DROP TABLE IF EXISTS historical_navs CASCADE;
    
    -- Create correct mf_nav_history table
    CREATE TABLE IF NOT EXISTS mf_nav_history (
        id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
        scheme_code VARCHAR(50) NOT NULL,
        isin VARCHAR(50),
        nav_date DATE NOT NULL,
        nav_price DECIMAL(10,4) NOT NULL,
        created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
        updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
        UNIQUE(scheme_code, nav_date)
    );
    
    -- Add indexes for better performance
    CREATE INDEX IF NOT EXISTS idx_mf_nav_history_scheme_code ON mf_nav_history(scheme_code);
    CREATE INDEX IF NOT EXISTS idx_mf_nav_history_nav_date ON mf_nav_history(nav_date);
    CREATE INDEX IF NOT EXISTS idx_mf_nav_history_scheme_date ON mf_nav_history(scheme_code, nav_date);
    
    -- Enable RLS
    ALTER TABLE mf_nav_history ENABLE ROW LEVEL SECURITY;
    
    -- Allow service role to bypass RLS
    CREATE POLICY IF NOT EXISTS "Service role full access" ON mf_nav_history
        USING (auth.role() = 'service_role')
        WITH CHECK (auth.role() = 'service_role');
    """
    
    print("📋 EXECUTING SCHEMA FIX SQL:")
    print("Please run this in Supabase SQL Editor:")
    print("\n" + "="*50)
    print(fix_schema_sql)
    print("="*50)
    
    # Test if mf_nav_history table exists after fix
    try:
        test_record = {
            'scheme_code': 'TEST',
            'isin': 'TEST123',
            'nav_date': '2024-01-01',
            'nav_price': 10.0000
        }
        
        response = supabase.table('mf_nav_history').insert(test_record).execute()
        
        if response.data:
            print("✅ mf_nav_history table exists and is working!")
            
            # Clean up test record
            supabase.table('mf_nav_history').delete().eq('scheme_code', 'TEST').execute()
            print("✅ Test record cleaned up")
            return True
        else:
            print("❌ Table exists but insert failed")
            return False
            
    except Exception as e:
        error_msg = str(e)
        if 'Could not find the table' in error_msg:
            print("❌ mf_nav_history table does not exist")
            print("🔧 Please run the SQL above first")
            return False
        else:
            print(f"❌ Other error: {e}")
            return False

if __name__ == "__main__":
    success = fix_database_schema()
    if success:
        print("\n🎉 Schema is ready!")
        print("🚀 Ready to run fixed historical loader!")
    else:
        print("\n⚠️ Please execute SQL first, then run fixed loader")

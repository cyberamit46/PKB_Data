#!/usr/bin/env python3
"""
Create historical_navs table in Supabase for WBR1 data
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_historical_navs_table():
    """Create historical_navs table with proper schema and constraints"""
    
    print("🔧 CREATING HISTORICAL_NAVS TABLE IN SUPABASE")
    print("=" * 60)
    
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
    
    # SQL to create the historical_navs table
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS historical_navs (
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
    CREATE INDEX IF NOT EXISTS idx_historical_navs_scheme_code ON historical_navs(scheme_code);
    CREATE INDEX IF NOT EXISTS idx_historical_navs_nav_date ON historical_navs(nav_date);
    CREATE INDEX IF NOT EXISTS idx_historical_navs_scheme_date ON historical_navs(scheme_code, nav_date);
    
    -- Add RLS policies (if needed)
    ALTER TABLE historical_navs ENABLE ROW LEVEL SECURITY;
    
    -- Allow service role to do everything (bypass RLS)
    CREATE POLICY IF NOT EXISTS "Service role can do everything" ON historical_navs
        USING (auth.role() = 'service_role')
        WITH CHECK (auth.role() = 'service_role');
    """
    
    try:
        # Execute the SQL using Supabase RPC
        response = supabase.rpc('exec_sql', {'sql': create_table_sql}).execute()
        
        if response.data:
            print("✅ Historical NAVs table created successfully!")
            print(f"   Response: {response.data}")
        else:
            print("⚠️ No response from SQL execution")
        
        # Verify table was created
        try:
            test_response = supabase.table('historical_navs').select('*').limit(1).execute()
            print("✅ Table verification successful - historical_navs table exists")
            return True
        except Exception as e:
            print(f"❌ Table verification failed: {e}")
            return False
    
    except Exception as e:
        print(f"❌ Error creating table: {e}")
        print("🔄 Trying alternative approach...")
        
        # Alternative: Use direct SQL execution via POST
        try:
            # This is a fallback method - you may need to use Supabase SQL editor directly
            print("💡 Please execute this SQL manually in Supabase SQL Editor:")
            print("\n" + "="*60)
            print(create_table_sql)
            print("="*60)
            print("\n📋 Steps:")
            print("1. Go to Supabase dashboard")
            print("2. Click on 'SQL Editor' in left sidebar")
            print("3. Paste and execute the SQL above")
            print("4. Then run the historical_loader.py script")
            return False
        except Exception as e2:
            print(f"❌ Alternative approach also failed: {e2}")
            return False

if __name__ == "__main__":
    success = create_historical_navs_table()
    if success:
        print("\n🎉 Table creation completed successfully!")
        print("🚀 Ready to process WBR1 and WBR2A data!")
    else:
        print("\n⚠️ Please create the table manually in Supabase SQL Editor")

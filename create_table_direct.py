#!/usr/bin/env python3
"""
Create historical_navs table using direct SQL execution
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_table_direct():
    """Create historical_navs table using direct approach"""
    
    print("🔧 CREATING HISTORICAL_NAVS TABLE DIRECTLY")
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
    
    # Try to create a test record to see if table exists
    try:
        test_record = {
            'scheme_code': 'TEST',
            'isin': 'TEST123',
            'nav_date': '2024-01-01',
            'nav_price': 10.0000
        }
        
        response = supabase.table('historical_navs').insert(test_record).execute()
        
        if response.data:
            print("✅ historical_navs table exists and is working!")
            
            # Clean up test record
            supabase.table('historical_navs').delete().eq('scheme_code', 'TEST').execute()
            print("✅ Test record cleaned up")
            return True
        else:
            print("❌ Table exists but insert failed")
            return False
            
    except Exception as e:
        error_msg = str(e)
        if 'Could not find the table' in error_msg:
            print("❌ historical_navs table does not exist")
            print("🔧 Please create the table manually using this SQL:")
            print("\n" + "="*60)
            sql = """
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

            -- Enable RLS
            ALTER TABLE historical_navs ENABLE ROW LEVEL SECURITY;

            -- Allow service role to bypass RLS
            CREATE POLICY IF NOT EXISTS "Service role full access" ON historical_navs
                USING (auth.role() = 'service_role')
                WITH CHECK (auth.role() = 'service_role');
            """
            print(sql)
            print("="*60)
            print("\n📋 Steps:")
            print("1. Go to Supabase dashboard")
            print("2. Click on 'SQL Editor' in left sidebar")
            print("3. Paste and execute the SQL above")
            print("4. Then run: python historical_loader.py")
            return False
        else:
            print(f"❌ Other error: {e}")
            return False

if __name__ == "__main__":
    success = create_table_direct()
    if success:
        print("\n🎉 Table is ready! Running historical loader...")
        # Import and run the historical loader
        import subprocess
        import sys
        try:
            result = subprocess.run([sys.executable, "historical_loader.py"], 
                                  cwd=Path(__file__).parent, 
                                  capture_output=False)
        except Exception as e:
            print(f"❌ Error running historical_loader: {e}")
    else:
        print("\n⚠️ Please create the table manually first")

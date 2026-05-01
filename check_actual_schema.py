#!/usr/bin/env python3
"""
Check Actual Database Schema - Get the real column names
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Core dependencies
try:
    from supabase import create_client
except ImportError as e:
    print(f"❌ Missing dependency: {e}")
    print("Please install: pip install supabase python-dotenv")
    sys.exit(1)

class SchemaChecker:
    """Check actual database schema"""
    
    def __init__(self):
        """Initialize Supabase connection"""
        env_path = Path(__file__).parent / "Resources" / ".env"
        load_dotenv(dotenv_path=env_path)
        
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
        self.supabase = create_client(self.supabase_url, self.supabase_service_key)
        
        print("✅ Connected to Supabase Data Fortress")
    
    def check_table_schema(self, table_name: str):
        """Check table schema by trying to select all columns"""
        print(f"\n🔍 Checking table schema: {table_name}")
        print("=" * 50)
        
        try:
            # Try to get sample data to see available columns
            response = self.supabase.table(table_name).select('*').limit(1).execute()
            
            if response.data:
                # Show all available columns
                columns = list(response.data[0].keys())
                print(f"📋 Available columns: {', '.join(columns)}")
                
                # Show sample data
                print(f"\n📄 Sample record:")
                for col, val in response.data[0].items():
                    print(f"  {col}: {val}")
            else:
                print(f"📭 No data found in {table_name}")
                # Try to get table info another way
                try:
                    response = self.supabase.table(table_name).select('*').execute()
                    if response.data:
                        columns = list(response.data[0].keys())
                        print(f"📋 Available columns: {', '.join(columns)}")
                except Exception as e:
                    print(f"❌ Could not determine schema: {e}")
                
        except Exception as e:
            print(f"❌ Error checking {table_name}: {e}")
    
    def run(self):
        """Check all relevant tables"""
        tables = ['investor_profiles', 'folios', 'portfolio_transactions']
        
        for table in tables:
            self.check_table_schema(table)

def main():
    try:
        checker = SchemaChecker()
        checker.run()
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

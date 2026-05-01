#!/usr/bin/env python3
"""
Check Database Structure - Debug script to understand actual data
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

class DatabaseStructureChecker:
    """Check actual database structure and data"""
    
    def __init__(self):
        """Initialize Supabase connection"""
        env_path = Path(__file__).parent / "Resources" / ".env"
        load_dotenv(dotenv_path=env_path)
        
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
        self.supabase = create_client(self.supabase_url, self.supabase_service_key)
        
        print("✅ Connected to Supabase Data Fortress")
    
    def check_table(self, table_name: str):
        """Check table structure and sample data"""
        print(f"\n🔍 Checking table: {table_name}")
        print("=" * 50)
        
        try:
            # Get sample data
            response = self.supabase.table(table_name).select('*').limit(5).execute()
            
            if response.data:
                print(f"📊 Total records: {len(response.data)} (showing first 5)")
                
                # Show column names
                if response.data:
                    columns = list(response.data[0].keys())
                    print(f"📋 Columns: {', '.join(columns)}")
                    
                    # Show sample data
                    for i, record in enumerate(response.data):
                        print(f"\n📄 Record {i+1}:")
                        for col, val in record.items():
                            print(f"  {col}: {val}")
            else:
                print(f"📭 No data found in {table_name}")
                
        except Exception as e:
            print(f"❌ Error checking {table_name}: {e}")
    
    def run(self):
        """Check all relevant tables"""
        tables = ['investor_profiles', 'folios', 'portfolio_transactions']
        
        for table in tables:
            self.check_table(table)

def main():
    try:
        checker = DatabaseStructureChecker()
        checker.run()
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

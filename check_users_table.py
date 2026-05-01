#!/usr/bin/env python3
"""
Check Users Table - Find existing users to get valid user_id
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

class UsersTableChecker:
    """Check users table to get valid user_id"""
    
    def __init__(self):
        """Initialize Supabase connection"""
        env_path = Path(__file__).parent / "Resources" / ".env"
        load_dotenv(dotenv_path=env_path)
        
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
        self.supabase = create_client(self.supabase_url, self.supabase_service_key)
        
        print("✅ Connected to Supabase Data Fortress")
    
    def check_users_table(self):
        """Check users table for existing records"""
        print("\n🔍 Checking users table...")
        print("=" * 50)
        
        try:
            response = self.supabase.table('users').select('*').execute()
            
            if response.data:
                print(f"📊 Found {len(response.data)} users:")
                for user in response.data:
                    print(f"📄 User: {user}")
                
                # Return first user_id for testing
                return response.data[0]['id']
            else:
                print("📭 No users found")
                return None
                
        except Exception as e:
            print(f"❌ Error checking users table: {e}")
            return None
    
    def run(self):
        """Run users table check"""
        return self.check_users_table()

def main():
    try:
        checker = UsersTableChecker()
        user_id = checker.run()
        if user_id:
            print(f"\n🎉 Found valid user_id: {user_id}")
        else:
            print("\n❌ No valid user_id found")
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

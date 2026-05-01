#!/usr/bin/env python3
"""
Discover Investor Profiles Schema v3 - Try with user_id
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

class SchemaDiscovererV3:
    """Discover actual schema by trying different field combinations"""
    
    def __init__(self):
        """Initialize Supabase connection"""
        env_path = Path(__file__).parent / "Resources" / ".env"
        load_dotenv(dotenv_path=env_path)
        
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
        self.supabase = create_client(self.supabase_url, self.supabase_service_key)
        
        print("✅ Connected to Supabase Data Fortress")
    
    def test_investor_profiles_schema(self):
        """Test different field combinations to discover actual schema"""
        print("\n🔍 Discovering investor_profiles schema...")
        print("=" * 50)
        
        # Try different field combinations with user_id
        test_combinations = [
            # Basic with user_id
            {'pan_number': 'ABC1234567', 'user_id': '00000000-0000-0000-0000-000000000000'},
            
            # Try different name fields
            {'pan_number': 'ABC1234567', 'user_id': '00000000-0000-0000-0000-000000000000', 'name': 'Test Investor'},
            {'pan_number': 'ABC1234567', 'user_id': '00000000-0000-0000-0000-000000000000', 'investor_name': 'Test Investor'},
            {'pan_number': 'ABC1234567', 'user_id': '00000000-0000-0000-0000-000000000000', 'full_name': 'Test Investor'},
            {'pan_number': 'ABC1234567', 'user_id': '00000000-0000-0000-0000-000000000000', 'client_name': 'Test Investor'},
            {'pan_number': 'ABC1234567', 'user_id': '00000000-0000-0000-0000-000000000000', 'holder_name': 'Test Investor'},
            {'pan_number': 'ABC1234567', 'user_id': '00000000-0000-0000-0000-000000000000', 'account_name': 'Test Investor'},
        ]
        
        for i, test_record in enumerate(test_combinations):
            print(f"\n📋 Test {i+1}: Trying fields {list(test_record.keys())}")
            
            try:
                response = self.supabase.table('investor_profiles').insert(test_record).execute()
                if response.data:
                    print(f"✅ SUCCESS! Inserted record with fields: {list(test_record.keys())}")
                    print(f"📄 Returned record: {response.data[0]}")
                    
                    # Get the actual columns from the returned record
                    actual_columns = list(response.data[0].keys())
                    print(f"🎯 Actual columns: {actual_columns}")
                    
                    # Clean up the test record
                    if response.data and len(response.data) > 0:
                        record_id = response.data[0].get('id')
                        if record_id:
                            self.supabase.table('investor_profiles').delete().eq('id', record_id).execute()
                            print("🧹 Cleaned up test record")
                    
                    return actual_columns
                else:
                    print("❌ No data returned")
                    
            except Exception as e:
                error_msg = str(e)
                if "Could not find the" in error_msg and "column" in error_msg:
                    print(f"❌ Column error: {error_msg}")
                elif "value too long" in error_msg:
                    print(f"❌ Length error: {error_msg}")
                else:
                    print(f"❌ Other error: {error_msg}")
        
        print("\n❌ Could not determine investor_profiles schema")
        return []
    
    def run(self):
        """Run schema discovery"""
        return self.test_investor_profiles_schema()

def main():
    try:
        discoverer = SchemaDiscovererV3()
        schema = discoverer.run()
        if schema:
            print(f"\n🎉 Discovered investor_profiles schema: {schema}")
        else:
            print("\n❌ Could not discover schema")
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

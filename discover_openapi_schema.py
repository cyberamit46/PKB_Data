#!/usr/bin/env python3
"""
Discover actual schema using Supabase OpenAPI specification
"""

import os
import requests
from pathlib import Path
from dotenv import load_dotenv

def discover_openapi_schema():
    """Discover actual schema using Supabase OpenAPI"""
    
    print("🔍 DISCOVERING OPENAPI SCHEMA")
    print("=" * 60)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Get Supabase URL and API key
    supabase_url = os.getenv('SUPABASE_URL')
    api_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    
    try:
        # Fetch the OpenAPI spec from Supabase
        print(f"📡 Fetching OpenAPI spec from: {supabase_url}")
        response = requests.get(f"{supabase_url}/rest/v1/?apikey={api_key}")
        
        if response.status_code == 200:
            schema = response.json()
            print("✅ SUCCESS: Fetched OpenAPI spec")
            
            # Find our target tables
            if 'definitions' in schema:
                definitions = schema['definitions']
                
                # Check investor_profiles table
                if 'investor_profiles' in definitions:
                    investor_table = definitions['investor_profiles']
                    if 'properties' in investor_table:
                        investor_columns = list(investor_table['properties'].keys())
                        print(f"\n📋 investor_profiles COLUMNS:")
                        for col in sorted(investor_columns):
                            print(f"  - {col}")
                    else:
                        print("\n❌ investor_profiles table has no properties defined")
                else:
                    print("\n❌ investor_profiles table not found in schema")
                
                # Check folios table
                if 'folios' in definitions:
                    folio_table = definitions['folios']
                    if 'properties' in folio_table:
                        folio_columns = list(folio_table['properties'].keys())
                        print(f"\n📋 folios COLUMNS:")
                        for col in sorted(folio_columns):
                            print(f"  - {col}")
                    else:
                        print("\n❌ folios table has no properties defined")
                else:
                    print("\n❌ folios table not found in schema")
                
                print(f"\n🔗 CONCLUSION:")
                print("✅ Discovered actual column names from OpenAPI spec")
                print("📊 Ready to create working WBR4 processor")
                
            else:
                print("❌ No definitions found in schema")
                
        else:
            print(f"❌ Failed to fetch OpenAPI spec: {response.status_code}")
            print(f"🔍 Response: {response.text}")
            
    except Exception as e:
        print(f"❌ Error discovering schema: {e}")

if __name__ == "__main__":
    discover_openapi_schema()

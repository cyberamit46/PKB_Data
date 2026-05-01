#!/usr/bin/env python3
"""
Discover the actual portfolio_transactions schema using OpenAPI spec
"""

import requests
import os
from dotenv import load_dotenv

def discover_transaction_schema():
    """Discover the actual portfolio_transactions schema"""
    
    print("🔍 DISCOVERING TRANSACTION SCHEMA")
    print("=" * 60)
    
    load_dotenv()
    supabase_url = os.getenv('SUPABASE_URL')
    api_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    
    try:
        # Try different endpoints for OpenAPI spec
        endpoints = [
            f"{supabase_url}/rest/v1/",
            f"{supabase_url}/rest/v1/?apikey={api_key}",
            f"{supabase_url}/rest/v1/openapi.json",
            f"{supabase_url}/rest/v1/openapi.json?apikey={api_key}"
        ]
        
        for endpoint in endpoints:
            try:
                print(f"📡 Trying endpoint: {endpoint}")
                response = requests.get(endpoint)
                
                if response.status_code == 200:
                    schema = response.json()
                    
                    # Try to find definitions in different locations
                    if 'definitions' in schema:
                        definitions = schema['definitions']
                        if 'portfolio_transactions' in definitions:
                            transaction_columns = list(definitions['portfolio_transactions']['properties'].keys())
                            print(f"✅ SUCCESS: Found portfolio_transactions schema")
                            print("portfolio_transactions columns:", transaction_columns)
                            return transaction_columns
                    
                    # Try components/schemas (OpenAPI 3.0)
                    if 'components' in schema and 'schemas' in schema['components']:
                        schemas = schema['components']['schemas']
                        if 'portfolio_transactions' in schemas:
                            transaction_columns = list(schemas['portfolio_transactions']['properties'].keys())
                            print(f"✅ SUCCESS: Found portfolio_transactions schema")
                            print("portfolio_transactions columns:", transaction_columns)
                            return transaction_columns
                    
                    print(f"❌ No portfolio_transactions schema found in this endpoint")
                    
                else:
                    print(f"❌ Failed with status: {response.status_code}")
                    
            except Exception as e:
                print(f"❌ Error with endpoint {endpoint}: {e}")
                continue
        
        # If OpenAPI doesn't work, try direct table query
        print("\n🔄 Trying direct table query...")
        try:
            headers = {
                'apikey': api_key,
                'Authorization': f'Bearer {api_key}'
            }
            response = requests.get(f"{supabase_url}/rest/v1/portfolio_transactions?limit=1", headers=headers)
            
            if response.status_code == 200:
                if response.text:
                    print("✅ SUCCESS: Table exists and has data")
                    print("📊 Table is accessible, but we need to infer schema from data")
                else:
                    print("✅ SUCCESS: Table exists but is empty")
                print("🔗 Ready to proceed with schema inference")
            else:
                print(f"❌ Direct query failed: {response.status_code}")
                
        except Exception as e:
            print(f"❌ Error with direct query: {e}")
        
    except Exception as e:
        print(f"❌ Error discovering schema: {e}")
    
    return None

if __name__ == "__main__":
    discover_transaction_schema()

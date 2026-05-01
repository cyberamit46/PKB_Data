#!/usr/bin/env python3
"""
Discover the actual portfolio_transactions schema using Supabase OpenAPI spec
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
        response = requests.get(f"{supabase_url}/rest/v1/?apikey={api_key}")
        schema = response.json()
        
        try:
            print("--- ACTUAL TRANSACTION SCHEMA ---")
            transaction_columns = list(schema['definitions']['portfolio_transactions']['properties'].keys())
            print("portfolio_transactions columns:", transaction_columns)
            
            print(f"\n📊 Total columns: {len(transaction_columns)}")
            print("🔗 Ready to fix transaction mapping")
            
            return transaction_columns
            
        except KeyError as e:
            print(f"Table not found in schema definitions: {e}")
            return None
            
    except Exception as e:
        print(f"Error fetching schema: {e}")
        return None

if __name__ == "__main__":
    discover_transaction_schema()

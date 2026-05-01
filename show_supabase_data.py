#!/usr/bin/env python3
"""
Show comprehensive data from Supabase tables
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def show_supabase_data():
    """Show comprehensive data from all Supabase tables"""
    
    print("📊 SUPABASE DATA DASHBOARD")
    print("=" * 80)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase with service role key
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    
    if not supabase_url or not supabase_service_key:
        print("❌ Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY")
        return
    
    supabase = create_client(supabase_url, supabase_service_key)
    logger.info("✅ Connected to Supabase with service role key")
    
    # Check portfolio_transactions table
    print(f"\n💳 PORTFOLIO_TRANSACTIONS TABLE:")
    print("-" * 50)
    try:
        response = supabase.table('portfolio_transactions')\
            .select('*')\
            .order('id', desc=True)\
            .limit(10)\
            .execute()
        
        if response.data:
            print(f"✅ Total recent records: {len(response.data)}")
            print(f"📋 Latest 10 Transactions:")
            for i, record in enumerate(response.data):
                print(f"\n{i+1}. {record.get('transaction_desc', 'N/A')[:40]}...")
                print(f"   📅 Date: {record.get('transaction_date', 'N/A')}")
                print(f"   💰 Amount: ₹{record.get('amount', 0):,.2f}")
                print(f"   📊 Units: {record.get('units', 0):,.4f}")
                print(f"   📈 NAV: ₹{record.get('nav', 0):,.4f}")
                print(f"   ⚖️ Balance Units: {record.get('balance_units', 0):,.4f}")
                print(f"   🏷️  Hash: {record.get('transaction_hash', 'N/A')[:16]}...")
                print(f"   📋 Folio: {record.get('folio', 'N/A')}")
        else:
            print("❌ No transactions found")
    
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Check investor_profiles table
    print(f"\n👥 INVESTOR_PROFILES TABLE:")
    print("-" * 50)
    try:
        response = supabase.table('investor_profiles')\
            .select('*')\
            .order('created_at', desc=True)\
            .limit(5)\
            .execute()
        
        if response.data:
            print(f"✅ Total recent records: {len(response.data)}")
            print(f"📋 Latest 5 Investors:")
            for i, record in enumerate(response.data):
                print(f"\n{i+1}. {record.get('name', 'N/A')}")
                print(f"   🆔 PAN: {record.get('pan', 'N/A')}")
                print(f"   📧 Email: {record.get('email', 'N/A')}")
                print(f"   📱 Phone: {record.get('phone', 'N/A')}")
                print(f"   🏠 City: {record.get('city', 'N/A')}")
                print(f"   📅 Created: {record.get('created_at', 'N/A')}")
        else:
            print("❌ No investor profiles found")
    
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Check folios table
    print(f"\n📋 FOLIOS TABLE:")
    print("-" * 50)
    try:
        response = supabase.table('folios')\
            .select('*')\
            .order('created_at', desc=True)\
            .limit(5)\
            .execute()
        
        if response.data:
            print(f"✅ Total recent records: {len(response.data)}")
            print(f"📋 Latest 5 Folios:")
            for i, record in enumerate(response.data):
                print(f"\n{i+1}. Folio: {record.get('folio_number', 'N/A')}")
                print(f"   🆔 PAN: {record.get('pan', 'N/A')}")
                print(f"   📊 Scheme: {record.get('scheme_name', 'N/A')[:40]}...")
                print(f"   🏢 AMC Code: {record.get('amc_code', 'N/A')}")
                print(f"   📅 Created: {record.get('created_at', 'N/A')}")
        else:
            print("❌ No folios found")
    
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Check email_sync_log table
    print(f"\n📧 EMAIL_SYNC_LOG TABLE:")
    print("-" * 50)
    try:
        response = supabase.table('email_sync_log')\
            .select('*')\
            .order('created_at', desc=True)\
            .limit(5)\
            .execute()
        
        if response.data:
            print(f"✅ Total recent records: {len(response.data)}")
            print(f"📋 Latest 5 Email Sync Logs:")
            for i, record in enumerate(response.data):
                print(f"\n{i+1}. Email UID: {record.get('email_uid', 'N/A')[:40]}...")
                print(f"   📊 Status: {record.get('status', 'N/A')}")
                print(f"   📅 Created: {record.get('created_at', 'N/A')}")
                print(f"   📝 Error: {record.get('error_message', 'N/A')[:40]}...")
        else:
            print("❌ No email sync logs found")
    
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Check historical_navs table
    print(f"\n💰 HISTORICAL_NAVS TABLE:")
    print("-" * 50)
    try:
        response = supabase.table('historical_navs')\
            .select('*')\
            .order('nav_date', desc=True)\
            .limit(10)\
            .execute()
        
        if response.data:
            print(f"✅ Total recent records: {len(response.data)}")
            print(f"📋 Latest 10 NAV Records:")
            for i, record in enumerate(response.data):
                print(f"\n{i+1}. Scheme: {record.get('scheme_code', 'N/A')}")
                print(f"   📅 Date: {record.get('nav_date', 'N/A')}")
                print(f"   💰 NAV: ₹{record.get('nav_price', 0):,.4f}")
                print(f"   🆔 ISIN: {record.get('isin', 'N/A')}")
                print(f"   📅 Created: {record.get('created_at', 'N/A')}")
        else:
            print("❌ No historical NAVs found")
    
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Summary statistics
    print(f"\n📈 SUMMARY STATISTICS:")
    print("=" * 50)
    
    try:
        # Count records in each table
        tables = ['portfolio_transactions', 'investor_profiles', 'folios', 'email_sync_log', 'historical_navs']
        
        for table in tables:
            try:
                response = supabase.table(table).select('id', count='exact').execute()
                if hasattr(response, 'count') and response.count:
                    count = response.count
                else:
                    # Fallback: get all records and count
                    response = supabase.table(table).select('id').execute()
                    count = len(response.data) if response.data else 0
                
                print(f"📊 {table}: {count:,} records")
            except Exception as e:
                print(f"📊 {table}: ❌ Error counting")
    
    except Exception as e:
        print(f"❌ Error generating summary: {e}")
    
    print(f"\n🔗 Supabase Dashboard: {supabase_url}")
    print(f"📊 To view more data, visit your Supabase dashboard")

if __name__ == "__main__":
    show_supabase_data()

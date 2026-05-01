#!/usr/bin/env python3
"""
Check if today's CAMS email data has been stored in Supabase
"""

import os
from datetime import datetime, date
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def check_today_data():
    """Check if today's CAMS data has been stored in Supabase"""
    
    print("🔍 CHECKING TODAY'S CAMS DATA IN SUPABASE")
    print("=" * 60)
    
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
    
    # Get today's date
    today = date.today().strftime('%Y-%m-%d')
    print(f"📅 Checking data for: {today}")
    
    # Check portfolio_transactions table
    print(f"\n📊 CHECKING PORTFOLIO_TRANSACTIONS TABLE:")
    try:
        # Query transactions created today (using the id field as proxy for date)
        response = supabase.table('portfolio_transactions')\
            .select('*')\
            .order('id', desc=True)\
            .limit(10)\
            .execute()
        
        if response.data:
            print(f"✅ Found {len(response.data)} recent transactions")
            
            # Show today's data (last few records)
            print(f"\n📋 RECENT TRANSACTIONS:")
            for i, record in enumerate(response.data[:5]):
                print(f"\nTransaction {i+1}:")
                print(f"  ID: {record.get('id', 'N/A')}")
                print(f"  Transaction Date: {record.get('transaction_date', 'N/A')}")
                print(f"  Transaction Desc: {record.get('transaction_desc', 'N/A')[:50]}...")
                print(f"  Amount: ₹{record.get('amount', 0):,.2f}")
                print(f"  Balance Units: {record.get('balance_units', 0):,.4f}")
                print(f"  Transaction Hash: {record.get('transaction_hash', 'N/A')[:16]}...")
        else:
            print("❌ No transactions found")
    
    except Exception as e:
        print(f"❌ Error checking portfolio_transactions: {e}")
    
    # Check investor_profiles table
    print(f"\n👥 CHECKING INVESTOR_PROFILES TABLE:")
    try:
        response = supabase.table('investor_profiles')\
            .select('*')\
            .order('updated_at', desc=True)\
            .limit(5)\
            .execute()
        
        if response.data:
            print(f"✅ Found {len(response.data)} recent investor profiles")
            
            print(f"\n📋 RECENT INVESTOR PROFILES:")
            for i, record in enumerate(response.data):
                print(f"\nInvestor {i+1}:")
                print(f"  PAN: {record.get('pan', 'N/A')}")
                print(f"  Name: {record.get('name', 'N/A')}")
                print(f"  Email: {record.get('email', 'N/A')}")
                print(f"  Updated: {record.get('updated_at', 'N/A')}")
        else:
            print("❌ No investor profiles found")
    
    except Exception as e:
        print(f"❌ Error checking investor_profiles: {e}")
    
    # Check folios table
    print(f"\n📋 CHECKING FOLIOS TABLE:")
    try:
        response = supabase.table('folios')\
            .select('*')\
            .order('updated_at', desc=True)\
            .limit(5)\
            .execute()
        
        if response.data:
            print(f"✅ Found {len(response.data)} recent folios")
            
            print(f"\n📋 RECENT FOLIOS:")
            for i, record in enumerate(response.data):
                print(f"\nFolio {i+1}:")
                print(f"  Folio Number: {record.get('folio_number', 'N/A')}")
                print(f"  PAN: {record.get('pan', 'N/A')}")
                print(f"  Scheme: {record.get('scheme_name', 'N/A')[:50]}...")
                print(f"  Updated: {record.get('updated_at', 'N/A')}")
        else:
            print("❌ No folios found")
    
    except Exception as e:
        print(f"❌ Error checking folios: {e}")
    
    # Check email_sync_log table
    print(f"\n📧 CHECKING EMAIL_SYNC_LOG TABLE:")
    try:
        response = supabase.table('email_sync_log')\
            .select('*')\
            .order('created_at', desc=True)\
            .limit(5)\
            .execute()
        
        if response.data:
            print(f"✅ Found {len(response.data)} recent email sync logs")
            
            print(f"\n📋 RECENT EMAIL SYNC LOGS:")
            for i, record in enumerate(response.data):
                print(f"\nLog {i+1}:")
                print(f"  Email UID: {record.get('email_uid', 'N/A')}")
                print(f"  Status: {record.get('status', 'N/A')}")
                print(f"  Created: {record.get('created_at', 'N/A')}")
        else:
            print("❌ No email sync logs found")
    
    except Exception as e:
        print(f"❌ Error checking email_sync_log: {e}")
    
    # Summary
    print(f"\n📈 SUMMARY:")
    print(f"✅ Data checking completed")
    print(f"📊 To view more data, visit your Supabase dashboard")
    print(f"🔗 Supabase URL: {supabase_url}")
    
    print(f"\n💡 HOW TO VIEW DATA IN SUPABASE:")
    print(f"1. Go to your Supabase dashboard")
    print(f"2. Click on 'Table Editor' in the left sidebar")
    print(f"3. Select the table you want to view:")
    print(f"   - portfolio_transactions (for transaction data)")
    print(f"   - investor_profiles (for investor data)")
    print(f"   - folios (for folio data)")
    print(f"   - email_sync_log (for email processing logs)")
    print(f"4. You can filter, sort, and export data from the dashboard")

if __name__ == "__main__":
    check_today_data()

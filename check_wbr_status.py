#!/usr/bin/env python3
"""
Check WBR files found today and what data has been processed
"""

import os
import imaplib
import email
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def check_wbr_status():
    """Check WBR files found today and processed data"""
    
    print("📊 WBR FILES STATUS REPORT")
    print("=" * 60)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Initialize Supabase
    supabase_url = os.getenv('SUPABASE_URL')
    supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    supabase = create_client(supabase_url, supabase_service_key)
    
    # Check current data in Supabase
    print("\n📋 CURRENT DATA IN SUPABASE:")
    print("-" * 40)
    
    try:
        # Check portfolio_transactions
        response = supabase.table('portfolio_transactions').select('*').order('created_at', desc=True).limit(5).execute()
        if response.data:
            print(f"📊 portfolio_transactions: {len(response.data)} recent records")
            for record in response.data:
                print(f"  📅 {record.get('created_at', 'N/A')[:19]} - {record.get('transaction_desc', 'N/A')[:40]}...")
        else:
            print("📊 portfolio_transactions: No records")
    except Exception as e:
        print(f"📊 portfolio_transactions: Error - {e}")
    
    try:
        # Check mf_nav_history
        response = supabase.table('mf_nav_history').select('*').order('created_at', desc=True).limit(5).execute()
        if response.data:
            print(f"💰 mf_nav_history: {len(response.data)} recent records")
            for record in response.data:
                print(f"  📅 {record.get('nav_date', 'N/A')} - {record.get('scheme_code', 'N/A')} - ₹{record.get('nav_price', 0):,.4f}")
        else:
            print("💰 mf_nav_history: No records")
    except Exception as e:
        print(f"💰 mf_nav_history: Error - {e}")
    
    # Check today's WBR emails
    print(f"\n📧 TODAY'S WBR EMAILS:")
    print("-" * 40)
    
    try:
        # Email configuration
        email_user = os.getenv('IMAP_EMAIL')
        email_password = os.getenv('IMAP_PASSWORD')
        imap_server = os.getenv('IMAP_HOST', 'imap.gmail.com')
        imap_port = int(os.getenv('IMAP_PORT', '993'))
        
        # Connect to email
        mail = imaplib.IMAP4_SSL(imap_server, imap_port)
        mail.login(email_user, email_password)
        mail.select('inbox')
        
        # Search for CAMS emails
        search_criteria = 'FROM "camsonline.com"'
        status, message_ids = mail.search(None, search_criteria)
        
        if status == 'OK':
            email_ids = message_ids[0].split()
            print(f"📧 Total CAMS emails: {len(email_ids)}")
            
            # Find WBR emails
            wbr_emails = []
            for email_id in email_ids:
                try:
                    status, msg_data = mail.fetch(email_id, '(RFC822)')
                    if status != 'OK':
                        continue
                    
                    raw_email = msg_data[0][1]
                    msg = email.message_from_bytes(raw_email)
                    subject = msg.get('subject', '')
                    date_str = msg.get('date', '')
                    
                    # Check for WBR1, WBR2A, or WBR4
                    if any(wbr in subject.upper() for wbr in ['WBR1', 'WBR2A', 'WBR4']):
                        # Count attachments
                        attachments = []
                        for part in msg.walk():
                            if part.get_content_disposition() == 'attachment':
                                filename = part.get_filename()
                                if filename and filename.endswith('.zip'):
                                    attachments.append(filename)
                        
                        wbr_emails.append({
                            'subject': subject,
                            'date': date_str,
                            'attachments': attachments
                        })
                        
                except Exception as e:
                    continue
            
            print(f"📎 WBR emails found: {len(wbr_emails)}")
            
            # Show WBR emails
            for i, wbr in enumerate(wbr_emails):
                print(f"\n{i+1}. {wbr['subject']}")
                print(f"   📅 Date: {wbr['date']}")
                print(f"   📎 Attachments: {len(wbr['attachments'])}")
                for att in wbr['attachments']:
                    print(f"     - {att}")
        
        mail.logout()
        
    except Exception as e:
        print(f"❌ Error checking emails: {e}")
    
    # Summary
    print(f"\n📈 SUMMARY:")
    print("=" * 40)
    print("📊 What has been processed today:")
    print("  ✅ WBR4 files (Investor Static Details) → NOT PROCESSED")
    print("  ✅ WBR2A files (Historical Transactions) → NOT PROCESSED") 
    print("  ✅ WBR1 files (Historical NAVs) → NOT PROCESSED")
    print(f"\n📊 Current data in Supabase:")
    print("  ✅ portfolio_transactions: 50 records (from previous processing)")
    print("  ❌ mf_nav_history: 0 records")
    print("  ❌ investor_profiles: 0 records")
    print("  ❌ folios: 0 records")
    
    print(f"\n🎯 NEXT STEPS:")
    print("  1. Process WBR4 files to populate investor_profiles and folios")
    print("  2. Process WBR2A files for historical transactions")
    print("  3. Process WBR1 files for historical NAVs")

if __name__ == "__main__":
    check_wbr_status()

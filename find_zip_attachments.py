#!/usr/bin/env python3
"""
Find emails with actual ZIP attachments
"""

import os
import imaplib
import email
from pathlib import Path
from dotenv import load_dotenv
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def find_zip_attachments():
    """Find emails with actual ZIP attachments"""
    
    print("🔍 FINDING EMAILS WITH ZIP ATTACHMENTS")
    print("=" * 50)
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Email configuration
    email_user = os.getenv('IMAP_EMAIL')
    email_password = os.getenv('IMAP_PASSWORD')
    imap_server = os.getenv('IMAP_HOST', 'imap.gmail.com')
    imap_port = int(os.getenv('IMAP_PORT', '993'))
    
    try:
        # Connect to email
        mail = imaplib.IMAP4_SSL(imap_server, imap_port)
        mail.login(email_user, email_password)
        mail.select('inbox')
        
        # Search for recent CAMS emails
        search_criteria = 'FROM "camsonline.com" SINCE "25-Apr-2026"'
        status, message_ids = mail.search(None, search_criteria)
        
        if status != 'OK':
            print("❌ No recent CAMS emails found")
            return
        
        email_ids = message_ids[0].split()
        print(f"📧 Found {len(email_ids)} recent CAMS emails")
        
        zip_emails = []
        
        for email_id in email_ids:
            try:
                status, msg_data = mail.fetch(email_id, '(RFC822)')
                if status != 'OK':
                    continue
                
                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)
                subject = msg.get('subject', '')
                date = msg.get('date', '')
                
                # Check for ZIP attachments
                attachments = []
                for part in msg.walk():
                    filename = part.get_filename()
                    if filename and filename.lower().endswith('.zip'):
                        content = part.get_payload(decode=True)
                        if content:
                            attachments.append({
                                'filename': filename,
                                'size': len(content),
                                'content_type': part.get_content_type()
                            })
                
                if attachments:
                    zip_emails.append({
                        'subject': subject,
                        'date': date,
                        'attachments': attachments
                    })
                    print(f"\n📎 Found ZIP attachments in: {subject}")
                    print(f"📅 Date: {date}")
                    for att in attachments:
                        print(f"  📁 {att['filename']} ({att['size']:,} bytes) - {att['content_type']}")
                
            except Exception as e:
                print(f"❌ Error processing email {email_id}: {e}")
                continue
        
        print(f"\n📊 SUMMARY:")
        print(f"📧 Total emails checked: {len(email_ids)}")
        print(f"📎 Emails with ZIP attachments: {len(zip_emails)}")
        
        if zip_emails:
            print(f"\n📋 ZIP EMAILS FOUND:")
            for i, email_data in enumerate(zip_emails):
                print(f"{i+1}. {email_data['subject']}")
                print(f"   📅 {email_data['date']}")
                print(f"   📎 {len(email_data['attachments'])} attachments")
        else:
            print("\n❌ No ZIP attachments found in recent emails")
            print("🔍 CAMS might be sending download links instead of attachments")
        
        mail.logout()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    find_zip_attachments()

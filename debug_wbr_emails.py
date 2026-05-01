#!/usr/bin/env python3
"""
Debug WBR email processing to find the issue
"""

import os
import imaplib
import email
from pathlib import Path
from dotenv import load_dotenv
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def debug_wbr_emails():
    """Debug WBR email processing"""
    
    print("🔍 DEBUGGING WBR EMAIL PROCESSING")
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
        
        # Search for CAMS emails
        search_criteria = 'FROM "camsonline.com"'
        status, message_ids = mail.search(None, search_criteria)
        
        if status != 'OK':
            print("❌ Search failed")
            return
        
        email_ids = message_ids[0].split()
        print(f"📧 Found {len(email_ids)} CAMS emails")
        
        # Find WBR emails
        wbr_emails = []
        wbr_email_ids = []
        
        for email_id in email_ids:
            try:
                status, msg_data = mail.fetch(email_id, '(RFC822)')
                if status != 'OK':
                    continue
                
                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)
                subject = msg.get('subject', '').upper()
                
                # Check for WBR1 or WBR2A
                if 'WBR1' in subject or 'WBR2A' in subject:
                    wbr_email_ids.append(email_id)
                    print(f"📎 Found WBR email: {subject}")
                    
                    # Check for attachments
                    email_data = {
                        'email_id': email_id.decode(),
                        'subject': msg.get('subject', ''),
                        'from': msg.get('from', ''),
                        'date': msg.get('date', ''),
                        'attachments': []
                    }
                    
                    for part in msg.walk():
                        if part.get_content_disposition() == 'attachment':
                            filename = part.get_filename()
                            if filename and filename.endswith('.zip'):
                                content = part.get_payload(decode=True)
                                email_data['attachments'].append({
                                    'filename': filename,
                                    'content': content
                                })
                                print(f"  📎 Attachment: {filename}")
                    
                    if email_data['attachments']:
                        wbr_emails.append(email_data)
                        print(f"  ✅ Added to processing list")
                    else:
                        print(f"  ❌ No ZIP attachments")
                        
            except Exception as e:
                print(f"❌ Error checking email {email_id}: {e}")
                continue
        
        print(f"\n📊 SUMMARY:")
        print(f"📧 Total CAMS emails: {len(email_ids)}")
        print(f"📎 WBR emails found: {len(wbr_email_ids)}")
        print(f"📎 WBR emails with attachments: {len(wbr_emails)}")
        
        if wbr_emails:
            print(f"\n📋 WBR EMAILS TO PROCESS:")
            for i, email_data in enumerate(wbr_emails):
                print(f"{i+1}. {email_data['subject']}")
                print(f"   Attachments: {len(email_data['attachments'])}")
        
        mail.logout()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    debug_wbr_emails()

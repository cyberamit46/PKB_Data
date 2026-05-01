#!/usr/bin/env python3
"""
Debug script to see what emails are in the inbox
"""

import imaplib
import email
import os
from pathlib import Path
from dotenv import load_dotenv

def debug_emails():
    """Debug email inbox to see what's available"""
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    # Email configuration
    email_user = os.getenv('IMAP_EMAIL')
    email_password = os.getenv('IMAP_PASSWORD')
    imap_server = os.getenv('IMAP_HOST', 'imap.gmail.com')
    imap_port = int(os.getenv('IMAP_PORT', '993'))
    
    print(f"🔍 DEBUGGING EMAIL INBOX FOR: {email_user}")
    
    try:
        # Connect to email server
        mail = imaplib.IMAP4_SSL(imap_server, imap_port)
        mail.login(email_user, email_password)
        mail.select('inbox')
        
        # Search for all CAMS emails
        print("\n📧 SEARCHING FOR ALL CAMS EMAILS...")
        status, message_ids = mail.search(None, 'FROM "camsonline.com"')
        
        if status == 'OK':
            email_ids = message_ids[0].split()
            print(f"Found {len(email_ids)} CAMS emails")
            
            # Show last 5 emails
            for i, email_id in enumerate(email_ids[-5:]):
                try:
                    status, msg_data = mail.fetch(email_id, '(RFC822)')
                    if status == 'OK':
                        raw_email = msg_data[0][1]
                        msg = email.message_from_bytes(raw_email)
                        
                        subject = msg.get('subject', '')
                        from_addr = msg.get('from', '')
                        date = msg.get('date', '')
                        
                        print(f"\nEmail {i+1}:")
                        print(f"  From: {from_addr}")
                        print(f"  Subject: {subject}")
                        print(f"  Date: {date}")
                        
                        # Check for attachments
                        attachments = []
                        for part in msg.walk():
                            if part.get_content_disposition() == 'attachment':
                                filename = part.get_filename()
                                if filename:
                                    attachments.append(filename)
                        
                        if attachments:
                            print(f"  Attachments: {attachments}")
                        
                except Exception as e:
                    print(f"Error processing email {email_id}: {e}")
        
        else:
            print("❌ No CAMS emails found")
        
        # Search for any emails with ZIP attachments
        print("\n📎 SEARCHING FOR EMAILS WITH ZIP ATTACHMENTS...")
        status, message_ids = mail.search(None, '(SUBJECT "WBR" OR SUBJECT "historical" OR SUBJECT "Since Inception")')
        
        if status == 'OK':
            email_ids = message_ids[0].split()
            print(f"Found {len(email_ids)} emails with WBR/historical keywords")
            
            # Show last 3 emails
            for i, email_id in enumerate(email_ids[-3:]):
                try:
                    status, msg_data = mail.fetch(email_id, '(RFC822)')
                    if status == 'OK':
                        raw_email = msg_data[0][1]
                        msg = email.message_from_bytes(raw_email)
                        
                        subject = msg.get('subject', '')
                        from_addr = msg.get('from', '')
                        
                        print(f"\nWBR Email {i+1}:")
                        print(f"  From: {from_addr}")
                        print(f"  Subject: {subject}")
                        
                        # Check for ZIP attachments
                        zip_attachments = []
                        for part in msg.walk():
                            if part.get_content_disposition() == 'attachment':
                                filename = part.get_filename()
                                if filename and filename.endswith('.zip'):
                                    zip_attachments.append(filename)
                        
                        if zip_attachments:
                            print(f"  ZIP Attachments: {zip_attachments}")
                        
                except Exception as e:
                    print(f"Error processing email {email_id}: {e}")
        
        mail.logout()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    debug_emails()

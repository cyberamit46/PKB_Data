#!/usr/bin/env python3
"""
Debug email parts to understand attachment structure
"""

import os
import imaplib
import email
from pathlib import Path
from dotenv import load_dotenv
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def debug_email_parts():
    """Debug email parts to understand attachment structure"""
    
    print("🔍 DEBUGGING EMAIL PARTS STRUCTURE")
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
        
        # Search for WBR1 email specifically
        search_criteria = 'SUBJECT "WBR1. NAV for a Period, Request Id:210155136R1"'
        status, message_ids = mail.search(None, search_criteria)
        
        if status != 'OK':
            print("❌ WBR1 email not found")
            return
        
        email_ids = message_ids[0].split()
        print(f"📧 Found {len(email_ids)} WBR1 emails")
        
        for email_id in email_ids:
            try:
                status, msg_data = mail.fetch(email_id, '(RFC822)')
                if status != 'OK':
                    continue
                
                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)
                subject = msg.get('subject', '')
                
                print(f"\n--- Processing Email Subject: {subject} ---")
                print(f"📧 Email structure analysis:")
                
                # Analyze all parts
                part_count = 0
                for part in msg.walk():
                    part_count += 1
                    print(f"\n📄 PART {part_count}:")
                    print(f"  Content-Type: {part.get_content_type()}")
                    print(f"  Content-Disposition: {part.get_content_disposition()}")
                    # Content-Transfer-Encoding not available on Message objects
                    
                    filename = part.get_filename()
                    print(f"  Filename: {filename}")
                    
                    if filename:
                        print(f"  Filename (lower): {filename.lower()}")
                        print(f"  Ends with .zip: {filename.lower().endswith('.zip')}")
                        
                        # Try to get content
                        try:
                            content = part.get_payload(decode=True)
                            if content:
                                print(f"  Content size: {len(content)} bytes")
                                print(f"  Content preview: {content[:100]}")
                            else:
                                print(f"  No content decoded")
                        except Exception as e:
                            print(f"  Error getting content: {e}")
                    
                    # Check for other indicators
                    if part.get_content_disposition() == 'attachment':
                        print(f"  ✅ This IS an attachment!")
                    
                    if 'zip' in part.get_content_type().lower():
                        print(f"  ✅ Content-Type contains 'zip'!")
                
                print(f"\n📊 Total parts found: {part_count}")
                
            except Exception as e:
                print(f"❌ Error processing email {email_id}: {e}")
                continue
        
        mail.logout()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    debug_email_parts()

#!/usr/bin/env python3
"""
Find emails with ZIP attachments specifically
"""

from src.services.email_fetcher import get_email_fetcher
import logging

logging.basicConfig(level=logging.INFO)

def find_zip_emails():
    """Find emails that actually have ZIP attachments"""
    
    fetcher = get_email_fetcher()

    if not fetcher.connect():
        print("Email connection failed")
        return
    
    print("=== Finding ZIP Attachment Emails ===")
    
    # Get CAMS emails
    message_ids = fetcher.search_emails_by_sender('@camsonline.com', days_back=7)
    print(f"Found {len(message_ids)} CAMS emails")
    
    zip_emails = []
    
    for i, msg_id in enumerate(message_ids):
        msg = fetcher.fetch_email(msg_id)
        if not msg:
            continue
        
        metadata = fetcher.extract_email_metadata(msg)
        attachments = fetcher.extract_zip_attachments(msg)
        
        if attachments:
            zip_emails.append({
                'message_id': msg_id,
                'subject': metadata.get('subject'),
                'sender': metadata.get('sender'),
                'attachments': attachments
            })
            print(f"Found ZIP email {len(zip_emails)}: {metadata.get('subject')}")
            print(f"  Attachments: {[att['filename'] for att in attachments]}")
            
            if len(zip_emails) >= 3:  # Limit to first 3
                break
    
    print(f"\nTotal emails with ZIP attachments: {len(zip_emails)}")
    
    if zip_emails:
        # Test first ZIP email
        email = zip_emails[0]
        print(f"\nTesting: {email['subject']}")
        
        # Get the full email data with deduplication check
        from src.services.db_service import SupabaseService
        db_service = SupabaseService()
        fetcher_with_db = get_email_fetcher(db_service=db_service)
        
        # Reconnect with db service
        fetcher_with_db.connect()
        
        # Get CAMS emails with proper processing
        cams_data = fetcher_with_db.fetch_cams_emails(days_back=7)
        print(f"CAMS emails returned by pipeline: {len(cams_data)}")
        
        if cams_data:
            print("First processed email:")
            email_data = cams_data[0]
            print(f"  Subject: {email_data['subject']}")
            print(f"  Attachments: {len(email_data['attachments'])}")
            print(f"  Email UID: {email_data['email_uid']}")
        
        fetcher_with_db.disconnect()
    
    fetcher.disconnect()

if __name__ == "__main__":
    find_zip_emails()

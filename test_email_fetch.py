#!/usr/bin/env python3
"""
Test script to debug email fetching and find ZIP attachments
"""

from src.services.email_fetcher import get_email_fetcher
from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def test_email_fetching():
    """Test email fetching and attachment extraction"""
    
    # Initialize services
    db_service = SupabaseService()
    fetcher = get_email_fetcher(db_service=db_service)

    if not fetcher.connect():
        print("Email connection failed")
        return
    
    print("Fetching emails with attachments...")
    
    # Fetch CAMS emails
    cams_data = fetcher.fetch_cams_emails(days_back=7)
    print(f"CAMS emails with ZIP attachments: {len(cams_data)}")
    
    # Fetch KFintech emails
    kfin_data = fetcher.fetch_kfintech_emails(days_back=7)
    print(f"KFintech emails with ZIP attachments: {len(kfin_data)}")
    
    # Show details of first few emails
    print("\n=== CAMS Emails ===")
    for i, email in enumerate(cams_data[:3]):
        print(f"CAMS Email {i+1}: {email['subject']} - {len(email['attachments'])} attachments")
        for att in email['attachments']:
            print(f"  - Attachment: {att['filename']} ({att['size']} bytes)")
    
    print("\n=== KFintech Emails ===")
    for i, email in enumerate(kfin_data[:3]):
        print(f"KFintech Email {i+1}: {email['subject']} - {len(email['attachments'])} attachments")
        for att in email['attachments']:
            print(f"  - Attachment: {att['filename']} ({att['size']} bytes)")
    
    # If no emails with attachments found, let's check some recent emails
    if len(cams_data) == 0 and len(kfin_data) == 0:
        print("\nNo emails with ZIP attachments found. Checking recent emails...")
        
        # Get some recent CAMS emails to inspect
        message_ids = fetcher.search_emails_by_sender('@camsonline.com', days_back=7)
        print(f"Found {len(message_ids)} CAMS emails total")
        
        # Check first 5 emails for attachments
        for i, msg_id in enumerate(message_ids[:5]):
            msg = fetcher.fetch_email(msg_id)
            if msg:
                metadata = fetcher.extract_email_metadata(msg)
                attachments = fetcher.extract_zip_attachments(msg)
                print(f"Email {i+1}: {metadata.get('subject', 'No subject')} - ZIP attachments: {len(attachments)}")
                
                # Show all attachments (not just ZIP)
                for part in msg.walk():
                    if part.get_content_disposition() == 'attachment':
                        filename = part.get_filename()
                        if filename:
                            print(f"  - Any attachment: {filename}")
    
    fetcher.disconnect()

if __name__ == "__main__":
    test_email_fetching()

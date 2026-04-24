#!/usr/bin/env python3
"""
Test the updated pipeline with preset passwords and KFIN link extraction
"""

from src.services.email_fetcher import get_email_fetcher
from src.services.file_processor import get_file_processor
from src.services.data_normalizer import get_data_normalizer
from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def test_updated_pipeline():
    """Test the updated pipeline with preset passwords"""
    
    # Initialize services
    db_service = SupabaseService()
    fetcher = get_email_fetcher(db_service=db_service)
    processor = get_file_processor()
    normalizer = get_data_normalizer()

    if not fetcher.connect():
        print("Email connection failed")
        return
    
    print("=== Testing Updated Pipeline ===")
    
    # Test CAMS emails with preset password
    print("\n1. Testing CAMS emails...")
    cams_data = fetcher.fetch_cams_emails(days_back=7)
    print(f"Found {len(cams_data)} CAMS emails")
    
    if cams_data:
        email = cams_data[0]
        print(f"Processing: {email['subject']}")
        
        # Test with preset password (no password provided - should use config)
        attachment = email['attachments'][0]
        result = processor.process_zip_file(
            zip_content=attachment['content'],
            password=None,  # Let it use preset password
            data_source="CAMS"
        )
        
        if result['metadata']['success']:
            print(f"SUCCESS! Found {len(result['holdings'])} holdings and {len(result['transactions'])} transactions")
        else:
            print(f"Failed: {result['metadata']['error']}")
    
    # Test KFintech emails with link extraction
    print("\n2. Testing KFintech emails...")
    kfin_data = fetcher.fetch_kfintech_emails(days_back=7)
    print(f"Found {len(kfin_data)} KFintech emails")
    
    if kfin_data:
        email = kfin_data[0]
        print(f"Processing: {email['subject']}")
        print(f"Has attachments: {len(email['attachments'])}")
        print(f"Has email body: {'Yes' if email.get('email_body') else 'No'}")
        
        # Extract links from email body
        if email.get('email_body'):
            links = processor.extract_kfin_download_links(email['email_body'])
            print(f"Found {len(links)} download links")
            for link in links[:3]:  # Show first 3 links
                print(f"  - {link}")
    
    fetcher.disconnect()

if __name__ == "__main__":
    test_updated_pipeline()

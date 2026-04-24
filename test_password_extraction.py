#!/usr/bin/env python3
"""
Test password-based ZIP extraction bypassing deduplication
"""

from src.services.email_fetcher import get_email_fetcher
from src.services.file_processor import get_file_processor
from src.services.data_normalizer import get_data_normalizer
import logging

logging.basicConfig(level=logging.INFO)

def test_password_extraction():
    """Test ZIP extraction with preset passwords without deduplication"""
    
    # Initialize services (without db_service to bypass deduplication)
    fetcher = get_email_fetcher()
    processor = get_file_processor()
    normalizer = get_data_normalizer()

    if not fetcher.connect():
        print("Email connection failed")
        return
    
    print("=== Testing Password-Based Extraction ===")
    
    # Get raw CAMS emails (bypass deduplication)
    message_ids = fetcher.search_emails_by_sender('@camsonline.com', days_back=7)
    print(f"Found {len(message_ids)} raw CAMS emails")
    
    # Test first few emails
    for i, msg_id in enumerate(message_ids[:3]):
        print(f"\n--- Testing Email {i+1} ---")
        
        msg = fetcher.fetch_email(msg_id)
        if not msg:
            continue
        
        metadata = fetcher.extract_email_metadata(msg)
        print(f"Subject: {metadata.get('subject')}")
        
        # Extract attachments
        attachments = fetcher.extract_zip_attachments(msg)
        print(f"Attachments: {len(attachments)}")
        
        if attachments:
            attachment = attachments[0]
            print(f"File: {attachment['filename']}")
            
            # Test with preset password
            print("Testing with preset password...")
            result = processor.process_zip_file(
                zip_content=attachment['content'],
                password=None,  # Should use preset password
                data_source="CAMS"
            )
            
            if result['metadata']['success']:
                print(f"SUCCESS! Extracted {len(result['holdings'])} holdings and {len(result['transactions'])} transactions")
                
                # Show sample data
                if result['holdings']:
                    print("Sample holding record:")
                    holding = result['holdings'][0]
                    for key, value in list(holding.items())[:5]:
                        print(f"  {key}: {value}")
                
                if result['transactions']:
                    print("Sample transaction record:")
                    transaction = result['transactions'][0]
                    for key, value in list(transaction.items())[:5]:
                        print(f"  {key}: {value}")
                
                # Test normalization
                normalized = normalizer.normalize_portfolio_data(result)
                print(f"Normalized: {len(normalized.get('holdings', []))} holdings, {len(normalized.get('transactions', []))} transactions")
                
                break  # Success - stop testing
            else:
                print(f"Failed: {result['metadata']['error']}")
        else:
            print("No attachments found")
    
    # Test KFIN link extraction
    print("\n=== Testing KFIN Link Extraction ===")
    kfin_message_ids = fetcher.search_emails_by_sender('@kfintech.com', days_back=7)
    print(f"Found {len(kfin_message_ids)} raw KFIN emails")
    
    for i, msg_id in enumerate(kfin_message_ids[:2]):
        print(f"\n--- Testing KFIN Email {i+1} ---")
        
        msg = fetcher.fetch_email(msg_id)
        if not msg:
            continue
        
        metadata = fetcher.extract_email_metadata(msg)
        print(f"Subject: {metadata.get('subject')}")
        
        # Extract email body
        email_body = fetcher.extract_email_body(msg)
        print(f"Email body length: {len(email_body)} characters")
        
        if email_body:
            # Extract links
            links = processor.extract_kfin_download_links(email_body)
            print(f"Found {len(links)} download links")
            
            for link in links[:3]:
                print(f"  - {link}")
                
                # Try downloading
                print(f"Testing download: {link[:50]}...")
                content = processor.download_kfin_file(link)
                if content:
                    print(f"Downloaded {len(content.getvalue())} bytes")
                    
                    # Try processing as ZIP
                    result = processor.process_zip_file(
                        zip_content=content,
                        password=None,  # Should use preset password
                        data_source="KFintech"
                    )
                    
                    if result['metadata']['success']:
                        print(f"SUCCESS! Extracted {len(result['holdings'])} holdings and {len(result['transactions'])} transactions")
                        break
                    else:
                        print(f"Processing failed: {result['metadata']['error']}")
    
    fetcher.disconnect()

if __name__ == "__main__":
    test_password_extraction()

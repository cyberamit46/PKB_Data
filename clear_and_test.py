#!/usr/bin/env python3
"""
Clear email sync log and test with new passwords
"""

from src.services.db_service import SupabaseService
from src.services.email_fetcher import get_email_fetcher
from src.services.file_processor import get_file_processor
from src.services.data_normalizer import get_data_normalizer
import logging

logging.basicConfig(level=logging.INFO)

def clear_and_test():
    """Clear email sync log and test pipeline with new passwords"""
    
    print("=== Clearing Email Sync Log ===")
    
    # Clear the email sync log to force reprocessing
    db_service = SupabaseService()
    try:
        # Delete all email sync log entries
        result = db_service.supabase.table('email_sync_log').delete().execute()
        print(f"Cleared {len(result.data) if result.data else 0} email sync log entries")
    except Exception as e:
        print(f"Error clearing sync log: {e}")
    
    print("\n=== Testing Pipeline with New Passwords ===")
    
    # Initialize services
    fetcher = get_email_fetcher(db_service=db_service)
    processor = get_file_processor()
    normalizer = get_data_normalizer()

    if not fetcher.connect():
        print("Email connection failed")
        return
    
    # Test manual processing of one email
    print("\n--- Testing CAMS email processing ---")
    cams_data = fetcher.fetch_cams_emails(days_back=7)
    print(f"Found {len(cams_data)} CAMS emails to process")
    
    if cams_data:
        email = cams_data[0]
        print(f"Processing: {email['subject']}")
        
        # Process attachments
        for i, attachment in enumerate(email['attachments']):
            print(f"Attachment {i+1}: {attachment['filename']}")
            
            result = processor.process_zip_file(
                zip_content=attachment['content'],
                password=None,  # Should use preset password 'cams06'
                data_source="CAMS"
            )
            
            if result['metadata']['success']:
                print(f"SUCCESS! Found {len(result['holdings'])} holdings and {len(result['transactions'])} transactions")
                
                # Show sample data
                if result['holdings']:
                    print("Sample holding:")
                    holding = result['holdings'][0]
                    for key, value in list(holding.items())[:5]:
                        print(f"  {key}: {value}")
                
                if result['transactions']:
                    print("Sample transaction:")
                    transaction = result['transactions'][0]
                    for key, value in list(transaction.items())[:5]:
                        print(f"  {key}: {value}")
                
                # Test normalization
                normalized = normalizer.normalize_portfolio_data(result)
                print(f"Normalized: {len(normalized.get('holdings', []))} holdings, {len(normalized.get('transactions', []))} transactions")
                
                # Store to database
                try:
                    # Log email processing
                    email_log = {
                        'email_uid': email['email_uid'],
                        'sender_email': email['sender_email'],
                        'subject': email['subject'],
                        'received_date': email['received_date'].isoformat(),
                        'data_source': email['data_source'],
                        'attachments_count': len(email['attachments']),
                        'processed': True,
                        'error_message': None
                    }
                    db_service.log_email_sync(email_log)
                    
                    # Store portfolio data
                    db_service.store_portfolio_data(normalized)
                    print("Data stored successfully to Supabase!")
                    
                except Exception as e:
                    print(f"Error storing data: {e}")
                
                break
            else:
                print(f"Failed: {result['metadata']['error']}")
    
    # Test KFIN emails
    print("\n--- Testing KFIN email processing ---")
    kfin_data = fetcher.fetch_kfintech_emails(days_back=7)
    print(f"Found {len(kfin_data)} KFIN emails to process")
    
    if kfin_data:
        email = kfin_data[0]
        print(f"Processing: {email['subject']}")
        print(f"Email body length: {len(email.get('email_body', ''))}")
        
        if email.get('email_body'):
            links = processor.extract_kfin_download_links(email['email_body'])
            print(f"Found {len(links)} download links")
            
            for link in links[:2]:
                print(f"Testing link: {link[:50]}...")
                content = processor.download_kfin_file(link)
                if content:
                    print(f"Downloaded {len(content.getvalue())} bytes")
                    
                    result = processor.process_zip_file(
                        zip_content=content,
                        password=None,  # Should use preset password 'karvy123'
                        data_source="KFintech"
                    )
                    
                    if result['metadata']['success']:
                        print(f"SUCCESS! Found {len(result['holdings'])} holdings and {len(result['transactions'])} transactions")
                        break
                    else:
                        print(f"Processing failed: {result['metadata']['error']}")
    
    fetcher.disconnect()
    print("\n=== Test Complete ===")

if __name__ == "__main__":
    clear_and_test()

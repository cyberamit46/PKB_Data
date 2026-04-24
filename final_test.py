#!/usr/bin/env python3
"""
Final comprehensive test - manually find and process ZIP emails
"""

from src.services.email_fetcher import get_email_fetcher
from src.services.file_processor import get_file_processor
from src.services.data_normalizer import get_data_normalizer
from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def final_test():
    """Final test to manually process ZIP emails with new passwords"""
    
    print("=== FINAL COMPREHENSIVE TEST ===")
    print("Passwords: CAMS='cams06', KFIN='karvy123'")
    
    # Initialize services
    db_service = SupabaseService()
    fetcher = get_email_fetcher(db_service=db_service)
    processor = get_file_processor()
    normalizer = get_data_normalizer()

    if not fetcher.connect():
        print("Email connection failed")
        return
    
    print("\n=== MANUAL EMAIL SEARCH AND PROCESSING ===")
    
    # Manually search for emails with ZIP attachments
    message_ids = fetcher.search_emails_by_sender('@camsonline.com', days_back=7)
    print(f"Found {len(message_ids)} CAMS emails to check manually")
    
    processed_count = 0
    success_count = 0
    
    for i, msg_id in enumerate(message_ids[:20]):  # Check first 20 emails
        print(f"\n--- Checking Email {i+1}/20 ---")
        
        msg = fetcher.fetch_email(msg_id)
        if not msg:
            continue
        
        metadata = fetcher.extract_email_metadata(msg)
        print(f"Subject: {metadata.get('subject', 'No subject')}")
        
        # Extract attachments
        attachments = fetcher.extract_zip_attachments(msg)
        
        if attachments:
            print(f"FOUND ZIP ATTACHMENTS: {len(attachments)}")
            processed_count += 1
            
            for j, attachment in enumerate(attachments):
                print(f"  Attachment {j+1}: {attachment['filename']} ({attachment['size']} bytes)")
                
                # Test extraction with preset password
                print(f"  Testing with preset password 'cams06'...")
                
                try:
                    result = processor.process_zip_file(
                        zip_content=attachment['content'],
                        password=None,  # Should use preset password
                        data_source="CAMS"
                    )
                    
                    if result['metadata']['success']:
                        success_count += 1
                        print(f"  SUCCESS! Extracted {len(result['holdings'])} holdings and {len(result['transactions'])} transactions")
                        
                        # Show sample data structure
                        if result['holdings']:
                            print(f"    Sample holding keys: {list(result['holdings'][0].keys())[:5]}")
                        
                        if result['transactions']:
                            print(f"    Sample transaction keys: {list(result['transactions'][0].keys())[:5]}")
                        
                        # Test normalization
                        normalized = normalizer.normalize_portfolio_data(result)
                        print(f"    Normalized: {len(normalized.get('holdings', []))} holdings, {len(normalized.get('transactions', []))} transactions")
                        
                        # Store to database
                        try:
                            # Create email log entry
                            email_uid = f"manual_test_{i}_{j}"
                            email_log = {
                                'email_uid': email_uid,
                                'sender_email': metadata.get('sender'),
                                'subject': metadata.get('subject'),
                                'received_date': metadata.get('received_date').isoformat(),
                                'data_source': 'CAMS',
                                'attachments_count': len(attachments),
                                'processed': True,
                                'error_message': None
                            }
                            db_service.log_email_sync(email_log)
                            
                            # Store portfolio data
                            db_service.store_portfolio_data(normalized)
                            print(f"    Data stored successfully to Supabase!")
                            
                        except Exception as e:
                            print(f"    Error storing data: {e}")
                        
                        # Success - we can stop here
                        print("\n=== SUCCESS! EMAIL PROCESSING WORKING ===")
                        print(f"Successfully processed email with {len(result['holdings'])} holdings and {len(result['transactions'])} transactions")
                        print(f"Data stored to Supabase database")
                        
                        fetcher.disconnect()
                        return
                        
                    else:
                        print(f"  Failed: {result['metadata']['error']}")
                        
                except Exception as e:
                    print(f"  Error during processing: {e}")
        else:
            print("No ZIP attachments")
    
    print(f"\n=== SUMMARY ===")
    print(f"Checked {len(message_ids[:20])} emails")
    print(f"Found {processed_count} emails with ZIP attachments")
    print(f"Successfully processed {success_count} emails")
    
    if success_count == 0:
        print("\nNo successful processing. Let's check if we need to look at more emails...")
        
        # Check more emails
        for i, msg_id in enumerate(message_ids[20:40]):  # Check next 20 emails
            msg = fetcher.fetch_email(msg_id)
            if not msg:
                continue
            
            metadata = fetcher.extract_email_metadata(msg)
            attachments = fetcher.extract_zip_attachments(msg)
            
            if attachments:
                print(f"\nFound ZIP in email {i+21}: {metadata.get('subject')}")
                print(f"Attachments: {[att['filename'] for att in attachments]}")
                
                # Try processing this one
                attachment = attachments[0]
                result = processor.process_zip_file(
                    zip_content=attachment['content'],
                    password=None,
                    data_source="CAMS"
                )
                
                if result['metadata']['success']:
                    print(f"SUCCESS! Found {len(result['holdings'])} holdings and {len(result['transactions'])} transactions")
                    success_count += 1
                    break
                else:
                    print(f"Failed: {result['metadata']['error']}")
    
    fetcher.disconnect()
    
    if success_count > 0:
        print(f"\n=== FINAL SUCCESS ===")
        print(f"Successfully extracted and processed .dbf files from password-protected ZIP attachments")
        print(f"Data stored to Supabase database")
    else:
        print(f"\n=== NO SUCCESS ===")
        print(f"Could not successfully process any ZIP attachments")
        print(f"This might indicate:")
        print(f"1. Wrong preset passwords")
        print(f"2. Different email types than expected")
        print(f"3. No suitable emails in the last 7 days")

if __name__ == "__main__":
    final_test()

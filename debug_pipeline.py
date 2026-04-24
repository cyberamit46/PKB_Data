#!/usr/bin/env python3
"""
Debug script to manually process emails and understand why pipeline isn't working
"""

from src.services.email_fetcher import get_email_fetcher
from src.services.file_processor import get_file_processor
from src.services.data_normalizer import get_data_normalizer
from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def debug_pipeline():
    """Debug the complete pipeline step by step"""
    
    # Initialize services
    db_service = SupabaseService()
    fetcher = get_email_fetcher(db_service=db_service)
    processor = get_file_processor()
    normalizer = get_data_normalizer()

    if not fetcher.connect():
        print("Email connection failed")
        return
    
    print("=== STEP 1: Fetching emails ===")
    
    # Fetch CAMS emails
    cams_data = fetcher.fetch_cams_emails(days_back=7)
    print(f"CAMS emails with ZIP attachments: {len(cams_data)}")
    
    if len(cams_data) == 0:
        print("No CAMS emails found. Let's check why...")
        
        # Get raw emails to debug
        message_ids = fetcher.search_emails_by_sender('@camsonline.com', days_back=7)
        print(f"Raw CAMS emails found: {len(message_ids)}")
        
        # Check first email manually
        if message_ids:
            msg = fetcher.fetch_email(message_ids[0])
            if msg:
                metadata = fetcher.extract_email_metadata(msg)
                print(f"First email subject: {metadata.get('subject')}")
                print(f"First email sender: {metadata.get('sender')}")
                
                # Check if it's marked as processed
                email_uid = f"{metadata.get('sender')}_{metadata.get('message_id')}"
                is_processed = fetcher.is_email_processed(email_uid)
                print(f"Is email marked as processed: {is_processed}")
                
                # Extract attachments
                attachments = fetcher.extract_zip_attachments(msg)
                print(f"ZIP attachments: {len(attachments)}")
                
                if attachments:
                    print("Processing first attachment...")
                    attachment = attachments[0]
                    
                    print("=== STEP 2: Processing ZIP file ===")
                    # Try to process the ZIP file
                    try:
                        result = processor.process_zip_file(
                            zip_content=attachment['content'],
                            password="PAN",  # Default password for CAMS/KFintech
                            data_source="CAMS"
                        )
                        print(f"Processing result: {result}")
                        
                        if result['holdings'] or result['transactions']:
                            print("=== STEP 3: Normalizing data ===")
                            normalized = normalizer.normalize_portfolio_data(result)
                            print(f"Normalized data keys: {list(normalized.keys())}")
                            print(f"Holdings: {len(normalized.get('holdings', []))}")
                            print(f"Transactions: {len(normalized.get('transactions', []))}")
                            
                            if normalized.get('holdings') or normalized.get('transactions'):
                                print("=== STEP 4: Storing to Supabase ===")
                                # Store to database
                                try:
                                    db_service.store_portfolio_data(normalized)
                                    print("Data stored successfully!")
                                except Exception as e:
                                    print(f"Error storing data: {e}")
                        else:
                            print("No data found in ZIP file")
                    except Exception as e:
                        print(f"Error processing ZIP: {e}")
    
    fetcher.disconnect()

if __name__ == "__main__":
    debug_pipeline()

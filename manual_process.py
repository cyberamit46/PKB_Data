#!/usr/bin/env python3
"""
Manually process one email to extract .dbf files and store data
"""

from src.services.email_fetcher import get_email_fetcher
from src.services.file_processor import get_file_processor
from src.services.data_normalizer import get_data_normalizer
from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def manual_process_email():
    """Manually process one email to test the complete pipeline"""
    
    # Initialize services
    db_service = SupabaseService()
    fetcher = get_email_fetcher(db_service=db_service)
    processor = get_file_processor()
    normalizer = get_data_normalizer()

    if not fetcher.connect():
        print("Email connection failed")
        return
    
    print("=== Fetching one CAMS email ===")
    
    # Get CAMS emails
    cams_data = fetcher.fetch_cams_emails(days_back=7)
    print(f"Found {len(cams_data)} CAMS emails with ZIP attachments")
    
    if cams_data:
        # Process first email manually (bypass deduplication)
        email = cams_data[0]
        print(f"Processing email: {email['subject']}")
        
        # Process each attachment
        for i, attachment in enumerate(email['attachments']):
            print(f"\n=== Processing attachment {i+1}: {attachment['filename']} ===")
            
            # Try different common passwords for CAMS/KFintech ZIP files
            passwords = ["PAN", "pan", "PASSWORD", "password", "123456", ""]
            
            for password in passwords:
                try:
                    print(f"Trying password: '{password}'")
                    result = processor.process_zip_file(
                        zip_content=attachment['content'],
                        password=password,
                        data_source="CAMS"
                    )
                    
                    if result['holdings'] or result['transactions']:
                        print(f"SUCCESS! Found {len(result['holdings'])} holdings and {len(result['transactions'])} transactions")
                        
                        # Show sample data
                        if result['holdings']:
                            print("Sample holding data:")
                            print(result['holdings'][0])
                        
                        if result['transactions']:
                            print("Sample transaction data:")
                            print(result['transactions'][0])
                        
                        # Normalize the data
                        print("\n=== Normalizing data ===")
                        normalized = normalizer.normalize_portfolio_data(result)
                        print(f"Normalized: {len(normalized.get('holdings', []))} holdings, {len(normalized.get('transactions', []))} transactions")
                        
                        # Store to database
                        print("\n=== Storing to Supabase ===")
                        try:
                            # Store email sync log first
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
                            print("Data stored successfully!")
                            
                        except Exception as e:
                            print(f"Error storing data: {e}")
                        
                        # Success - break out of password loop
                        break
                    else:
                        print(f"No data found with password '{password}'")
                        
                except Exception as e:
                    print(f"Error with password '{password}': {e}")
                    continue
            
            # If we successfully processed one attachment, we can stop
            if result['holdings'] or result['transactions']:
                break
    
    fetcher.disconnect()

if __name__ == "__main__":
    manual_process_email()

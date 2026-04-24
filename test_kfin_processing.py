#!/usr/bin/env python3
"""
Test KFIN email processing specifically
"""

from src.services.email_fetcher import get_email_fetcher
from src.services.file_processor import get_file_processor
from src.services.data_normalizer import get_data_normalizer
from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def test_kfin_processing():
    """Test KFIN email processing end-to-end"""
    
    print("=== TESTING KFIN EMAIL PROCESSING ===")
    
    # Initialize services
    db_service = SupabaseService()
    fetcher = get_email_fetcher(db_service=db_service)
    processor = get_file_processor()
    normalizer = get_data_normalizer()

    if not fetcher.connect():
        print("Email connection failed")
        return
    
    print("\n📧 FETCHING KFIN EMAILS...")
    kfin_data = fetcher.fetch_kfintech_emails(days_back=7)
    print(f"Found {len(kfin_data)} KFIN emails to process")
    
    if kfin_data:
        print(f"\n🔍 ANALYZING KFIN EMAILS:")
        
        for i, email in enumerate(kfin_data[:3]):  # Test first 3 emails
            print(f"\n--- KFIN Email {i+1} ---")
            print(f"Subject: {email['subject']}")
            print(f"Sender: {email['sender_email']}")
            print(f"Has attachments: {len(email.get('attachments', []))}")
            print(f"Has email body: {'Yes' if email.get('email_body') else 'No'}")
            
            if email.get('email_body'):
                print(f"Email body length: {len(email['email_body'])} characters")
                
                # Extract links
                links = processor.extract_kfin_download_links(email['email_body'])
                print(f"Found {len(links)} download links")
                
                for j, link in enumerate(links[:2]):  # Test first 2 links
                    print(f"  Link {j+1}: {link[:80]}...")
                    
                    # Try downloading
                    print(f"  Downloading...")
                    content = processor.download_kfin_file(link)
                    if content:
                        print(f"  Downloaded {len(content.getvalue())} bytes")
                        
                        # Try processing as ZIP
                        print(f"  Processing ZIP with password 'karvy123'...")
                        result = processor.process_zip_file(
                            zip_content=content,
                            password=None,  # Should use preset password
                            data_source="KFintech"
                        )
                        
                        if result['metadata']['success']:
                            print(f"  SUCCESS! Extracted {len(result['holdings'])} holdings and {len(result['transactions'])} transactions")
                            
                            # Show sample data
                            if result['holdings']:
                                print(f"    Sample holding: {list(result['holdings'][0].keys())[:5]}")
                            
                            if result['transactions']:
                                print(f"    Sample transaction: {list(result['transactions'][0].keys())[:5]}")
                            
                            # Test normalization
                            normalized = normalizer.normalize_portfolio_data(result)
                            print(f"    Normalized: {len(normalized.get('holdings', []))} holdings, {len(normalized.get('transactions', []))} transactions")
                            
                            # Store to database
                            try:
                                # Log email processing
                                email_log = {
                                    'email_uid': email['email_uid'],
                                    'sender_email': email['sender_email'],
                                    'subject': email['subject'],
                                    'received_date': email['received_date'].isoformat(),
                                    'data_source': email['data_source'],
                                    'attachments_count': len(email.get('attachments', [])),
                                    'processed': True,
                                    'error_message': None
                                }
                                db_service.log_email_sync(email_log)
                                
                                # Store portfolio data
                                db_service.store_portfolio_data(normalized)
                                print(f"    Data stored successfully to Supabase!")
                                
                                # Success - we can stop here
                                print(f"\n🎉 KFIN PROCESSING SUCCESS!")
                                print(f"Successfully extracted and stored KFIN data to Supabase")
                                
                                fetcher.disconnect()
                                return
                                
                            except Exception as e:
                                print(f"    Error storing data: {e}")
                        else:
                            print(f"  Processing failed: {result['metadata']['error']}")
                    else:
                        print(f"  Download failed")
            else:
                print("No email body content found")
    
    print(f"\n❌ KFIN PROCESSING STATUS:")
    print(f"No successful KFIN data extraction and storage completed")
    print(f"This indicates issues with:")
    print(f"1. KFIN email body extraction")
    print(f"2. KFIN link extraction")
    print(f"3. KFIN file downloading")
    print(f"4. KFIN ZIP password ('karvy123')")
    print(f"5. KFIN data normalization")
    
    fetcher.disconnect()

if __name__ == "__main__":
    test_kfin_processing()

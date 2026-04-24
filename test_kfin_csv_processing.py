#!/usr/bin/env python3
"""
Test KFIN CSV processing with updated pipeline
"""

from src.services.email_fetcher import get_email_fetcher
from src.services.file_processor import get_file_processor
from src.services.data_normalizer import get_data_normalizer
from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def test_kfin_csv_processing():
    """Test KFIN CSV processing end-to-end"""
    
    print("=== TESTING KFIN CSV PROCESSING ===")
    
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
        print(f"\n🔍 PROCESSING KFIN EMAILS WITH CSV SUPPORT:")
        
        for i, email in enumerate(kfin_data[:2]):  # Test first 2 emails
            print(f"\n--- KFIN Email {i+1} ---")
            print(f"Subject: {email['subject']}")
            print(f"Sender: {email['sender_email']}")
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
                        
                        # Try processing as CSV first (new capability)
                        print(f"  Processing as CSV with password 'karvy123'...")
                        csv_result = processor.process_csv_file(
                            csv_content=content,
                            password=None,  # Should use preset password
                            data_source="KFintech"
                        )
                        
                        if csv_result['metadata']['success']:
                            print(f"  CSV SUCCESS! Extracted {len(csv_result['holdings'])} holdings and {len(csv_result['transactions'])} transactions")
                            
                            # Show sample data
                            if csv_result['holdings']:
                                print(f"    Sample holding: {list(csv_result['holdings'][0].keys())[:5]}")
                                print(f"    Sample client: {csv_result['holdings'][0].get('investor_name', 'N/A')}")
                            
                            if csv_result['transactions']:
                                print(f"    Sample transaction: {list(csv_result['transactions'][0].keys())[:5]}")
                                print(f"    Sample client: {csv_result['transactions'][0].get('investor_name', 'N/A')}")
                            
                            # Test normalization
                            normalized_holdings = normalizer.normalize_holdings_batch(csv_result['holdings'])
                            normalized_transactions = normalizer.normalize_transactions_batch(csv_result['transactions'])
                            print(f"    Normalized: {len(normalized_holdings)} holdings, {len(normalized_transactions)} transactions")
                            
                            normalized = {
                                'holdings': normalized_holdings,
                                'transactions': normalized_transactions
                            }
                            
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
                                print(f"\n🎉 KFIN CSV PROCESSING SUCCESS!")
                                print(f"Successfully extracted and stored KFIN CSV data to Supabase")
                                
                                fetcher.disconnect()
                                return
                                
                            except Exception as e:
                                print(f"    Error storing data: {e}")
                        else:
                            print(f"  CSV processing failed: {csv_result['metadata']['error']}")
                            
                            # Try fallback to ZIP processing
                            print(f"  Trying fallback to ZIP processing...")
                            zip_result = processor.process_zip_file(
                                zip_content=content,
                                password=None,  # Should use preset password
                                data_source="KFintech"
                            )
                            
                            if zip_result['metadata']['success']:
                                print(f"  ZIP SUCCESS! Extracted {len(zip_result['holdings'])} holdings and {len(zip_result['transactions'])} transactions")
                                
                                # Process and store ZIP data
                                normalized_holdings = normalizer.normalize_holdings_batch(zip_result['holdings'])
                                normalized_transactions = normalizer.normalize_transactions_batch(zip_result['transactions'])
                                
                                normalized = {
                                    'holdings': normalized_holdings,
                                    'transactions': normalized_transactions
                                }
                                try:
                                    db_service.log_email_sync({
                                        'email_uid': email['email_uid'],
                                        'sender_email': email['sender_email'],
                                        'subject': email['subject'],
                                        'received_date': email['received_date'].isoformat(),
                                        'data_source': email['data_source'],
                                        'attachments_count': len(email.get('attachments', [])),
                                        'processed': True,
                                        'error_message': None
                                    })
                                    db_service.store_portfolio_data(normalized)
                                    print(f"  ZIP data stored successfully to Supabase!")
                                    
                                    print(f"\n🎉 KFIN ZIP PROCESSING SUCCESS!")
                                    fetcher.disconnect()
                                    return
                                    
                                except Exception as e:
                                    print(f"  Error storing ZIP data: {e}")
                            else:
                                print(f"  ZIP processing also failed: {zip_result['metadata']['error']}")
                    else:
                        print(f"  Download failed")
            else:
                print("No email body content found")
    
    print(f"\n❌ KFIN CSV PROCESSING STATUS:")
    print(f"No successful KFIN CSV data extraction and storage completed")
    
    fetcher.disconnect()

if __name__ == "__main__":
    test_kfin_csv_processing()

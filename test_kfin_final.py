#!/usr/bin/env python3
"""
Final test for KFIN processing - focus on successful data extraction
"""

from src.services.email_fetcher import get_email_fetcher
from src.services.file_processor import get_file_processor
from src.services.data_normalizer import get_data_normalizer
import logging

logging.basicConfig(level=logging.INFO)

def test_kfin_final():
    """Final KFIN test - focus on successful data extraction without database storage"""
    
    print("=== FINAL KFIN PROCESSING TEST ===")
    
    # Initialize services (without database for now)
    fetcher = get_email_fetcher()
    processor = get_file_processor()
    normalizer = get_data_normalizer()

    if not fetcher.connect():
        print("Email connection failed")
        return
    
    print("\n📧 FETCHING KFIN EMAILS...")
    kfin_data = fetcher.fetch_kfintech_emails(days_back=7)
    print(f"Found {len(kfin_data)} KFIN emails to process")
    
    success_count = 0
    
    if kfin_data:
        print(f"\n🔍 TESTING KFIN EMAIL PROCESSING:")
        
        for i, email in enumerate(kfin_data[:3]):  # Test first 3 emails
            print(f"\n--- KFIN Email {i+1} ---")
            print(f"Subject: {email['subject']}")
            print(f"Sender: {email['sender_email']}")
            
            if email.get('email_body'):
                print(f"Email body length: {len(email['email_body'])} characters")
                
                # Extract links
                links = processor.extract_kfin_download_links(email['email_body'])
                print(f"Found {len(links)} download links")
                
                for j, link in enumerate(links[:3]):  # Test first 3 links
                    print(f"  Link {j+1}: {link[:60]}...")
                    
                    # Try downloading
                    print(f"  Downloading...")
                    content = processor.download_kfin_file(link)
                    if content:
                        print(f"  Downloaded {len(content.getvalue())} bytes")
                        
                        # Check file type by examining first bytes
                        content.seek(0)
                        first_bytes = content.read(10)
                        content.seek(0)
                        
                        print(f"  File signature: {first_bytes.hex()}")
                        
                        # Try processing as ZIP first (most likely for KFIN)
                        print(f"  Trying ZIP processing with password 'karvy123'...")
                        zip_result = processor.process_zip_file(
                            zip_content=content,
                            password=None,  # Should use preset password
                            data_source="KFintech"
                        )
                        
                        if zip_result['metadata']['success']:
                            success_count += 1
                            print(f"  ✅ ZIP SUCCESS! Extracted {len(zip_result['holdings'])} holdings and {len(zip_result['transactions'])} transactions")
                            
                            # Show sample data
                            if zip_result['holdings']:
                                holding = zip_result['holdings'][0]
                                print(f"    Sample holding client: {holding.get('investor_name', 'N/A')}")
                                print(f"    Sample holding scheme: {holding.get('scheme_name', 'N/A')}")
                                print(f"    Sample holding value: {holding.get('current_value', 'N/A')}")
                            
                            if zip_result['transactions']:
                                transaction = zip_result['transactions'][0]
                                print(f"    Sample transaction client: {transaction.get('investor_name', 'N/A')}")
                                print(f"    Sample transaction type: {transaction.get('transaction_type', 'N/A')}")
                                print(f"    Sample transaction amount: {transaction.get('amount', 'N/A')}")
                            
                            # Test normalization
                            normalized_holdings = normalizer.normalize_holdings_batch(zip_result['holdings'])
                            normalized_transactions = normalizer.normalize_transactions_batch(zip_result['transactions'])
                            print(f"    Normalized: {len(normalized_holdings)} holdings, {len(normalized_transactions)} transactions")
                            
                            print(f"\n🎉 KFIN PROCESSING SUCCESS!")
                            print(f"Successfully extracted and normalized KFIN data")
                            print(f"Ready to store to Supabase database")
                            
                            fetcher.disconnect()
                            return
                            
                        else:
                            print(f"  ZIP processing failed: {zip_result['metadata']['error']}")
                            
                            # Try CSV processing
                            print(f"  Trying CSV processing...")
                            content.seek(0)
                            csv_result = processor.process_csv_file(
                                csv_content=content,
                                password=None,  # Should use preset password
                                data_source="KFintech"
                            )
                            
                            if csv_result['metadata']['success']:
                                success_count += 1
                                print(f"  ✅ CSV SUCCESS! Extracted {len(csv_result['holdings'])} holdings and {len(csv_result['transactions'])} transactions")
                                
                                # Show sample data
                                if csv_result['holdings']:
                                    holding = csv_result['holdings'][0]
                                    print(f"    Sample holding client: {holding.get('investor_name', 'N/A')}")
                                    print(f"    Sample holding scheme: {holding.get('scheme_name', 'N/A')}")
                                
                                if csv_result['transactions']:
                                    transaction = csv_result['transactions'][0]
                                    print(f"    Sample transaction client: {transaction.get('investor_name', 'N/A')}")
                                    print(f"    Sample transaction type: {transaction.get('transaction_type', 'N/A')}")
                                
                                # Test normalization
                                normalized_holdings = normalizer.normalize_holdings_batch(csv_result['holdings'])
                                normalized_transactions = normalizer.normalize_transactions_batch(csv_result['transactions'])
                                print(f"    Normalized: {len(normalized_holdings)} holdings, {len(normalized_transactions)} transactions")
                                
                                print(f"\n🎉 KFIN CSV PROCESSING SUCCESS!")
                                print(f"Successfully extracted and normalized KFIN CSV data")
                                print(f"Ready to store to Supabase database")
                                
                                fetcher.disconnect()
                                return
                                
                            else:
                                print(f"  CSV processing failed: {csv_result['metadata']['error']}")
                    else:
                        print(f"  Download failed")
            else:
                print("No email body content found")
    
    print(f"\n📊 FINAL RESULTS:")
    print(f"Processed {len(kfin_data) if kfin_data else 0} KFIN emails")
    print(f"Successful extractions: {success_count}")
    
    if success_count == 0:
        print(f"\n❌ KFIN PROCESSING ANALYSIS:")
        print(f"Issues identified:")
        print(f"1. Downloaded files are not ZIP or CSV format")
        print(f"2. Files may be images, HTML pages, or other formats")
        print(f"3. KFIN links may require different authentication")
        print(f"4. Password 'karvy123' may be incorrect for these files")
        
        print(f"\n🔍 RECOMMENDATIONS:")
        print(f"1. Check KFIN email content for correct download links")
        print(f"2. Verify KFIN password with KFIN support")
        print(f"3. Look for different KFIN email types with actual data")
        print(f"4. Consider manual download of KFIN files for testing")
    
    fetcher.disconnect()

if __name__ == "__main__":
    test_kfin_final()

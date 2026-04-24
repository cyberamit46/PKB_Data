#!/usr/bin/env python3
"""
Try different password patterns for CAMS/KFintech ZIP files
"""

from src.services.email_fetcher import get_email_fetcher
from src.services.file_processor import get_file_processor
import logging

logging.basicConfig(level=logging.INFO)

def try_passwords():
    """Try various password patterns for ZIP files"""
    
    # Initialize services
    fetcher = get_email_fetcher()
    processor = get_file_processor()

    if not fetcher.connect():
        print("Email connection failed")
        return
    
    print("=== Getting one email to test passwords ===")
    
    # Get CAMS emails
    cams_data = fetcher.fetch_cams_emails(days_back=7)
    print(f"Found {len(cams_data)} CAMS emails with ZIP attachments")
    
    if cams_data:
        email = cams_data[0]
        attachment = email['attachments'][0]
        
        print(f"Testing with email: {email['subject']}")
        print(f"Attachment: {attachment['filename']}")
        
        # Common password patterns for CAMS/KFintech
        passwords = [
            # PAN formats (common Indian PAN patterns)
            "AAAAA1234A",  # Generic PAN format
            "ABCDE1234F",  # Another PAN format
            "AAAPL1234C",  # PAN-like format
            
            # Based on file name patterns
            "206472129R9",  # From filename
            "15042026072243",  # From filename
            
            # Common defaults
            "PAN", "pan", "Pan",
            "PASSWORD", "password", "Password",
            "123456", "12345", "1234",
            "ADMIN", "admin", "Admin",
            "",  # No password
            
            # Email account related
            "gorakhpur",  # Part of email
            "arg",  # Part of email
            
            # Date-based
            "2026", "15042026",  # From file date
            
            # Request ID based
            "206472129",  # Request ID without R9
        ]
        
        print(f"Trying {len(passwords)} different passwords...")
        
        for i, password in enumerate(passwords):
            try:
                print(f"[{i+1}/{len(passwords)}] Trying: '{password}'")
                result = processor.process_zip_file(
                    zip_content=attachment['content'],
                    password=password,
                    data_source="CAMS"
                )
                
                if result['holdings'] or result['transactions']:
                    print(f"SUCCESS! Password '{password}' worked!")
                    print(f"Found {len(result['holdings'])} holdings and {len(result['transactions'])} transactions")
                    
                    # Show sample data
                    if result['holdings']:
                        print("Sample holding:")
                        for key, value in list(result['holdings'][0].items())[:5]:
                            print(f"  {key}: {value}")
                    
                    if result['transactions']:
                        print("Sample transaction:")
                        for key, value in list(result['transactions'][0].items())[:5]:
                            print(f"  {key}: {value}")
                    
                    return password, result
                
            except Exception as e:
                if "Bad password" not in str(e):
                    print(f"Error with password '{password}': {e}")
                continue
        
        print("No password worked. Let's try to inspect the ZIP file structure...")
        
        # Try to get more info about the ZIP
        import zipfile
        from io import BytesIO
        
        try:
            zip_file = zipfile.ZipFile(attachment['content'])
            print("ZIP file contents:")
            for info in zip_file.infolist():
                print(f"  - {info.filename} (encrypted: {info.flag_bits & 0x1 != 0})")
        except Exception as e:
            print(f"Could not inspect ZIP: {e}")
    
    fetcher.disconnect()
    return None, None

if __name__ == "__main__":
    try_passwords()

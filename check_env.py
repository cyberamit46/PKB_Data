#!/usr/bin/env python3
"""
Check environment variables for RTA receiver
"""

import os
from pathlib import Path
from dotenv import load_dotenv

def check_environment():
    """Check all required environment variables"""
    
    # Load environment
    env_path = Path(__file__).parent / "Resources" / ".env"
    load_dotenv(dotenv_path=env_path)
    
    print("🔍 CHECKING ENVIRONMENT VARIABLES:")
    
    # Check Supabase variables
    print(f"\n📊 SUPABASE:")
    print(f"  SUPABASE_URL: {'✅' if os.getenv('SUPABASE_URL') else '❌'}")
    print(f"  SUPABASE_SERVICE_ROLE_KEY: {'✅' if os.getenv('SUPABASE_SERVICE_ROLE_KEY') else '❌'}")
    
    # Check email variables
    print(f"\n📧 EMAIL:")
    email_user = os.getenv('IMAP_EMAIL')
    email_password = os.getenv('IMAP_PASSWORD')
    print(f"  IMAP_EMAIL: {'✅' if email_user else '❌'}")
    print(f"  IMAP_PASSWORD: {'✅' if email_password else '❌'}")
    print(f"  IMAP_HOST: {os.getenv('IMAP_HOST', 'imap.gmail.com')}")
    print(f"  IMAP_PORT: {os.getenv('IMAP_PORT', '993')}")
    
    # Check ZIP password
    print(f"\n🔐 ZIP:")
    zip_password = os.getenv('CAMS_ZIP_PASSWORD')
    print(f"  CAMS_ZIP_PASSWORD: {'✅' if zip_password else '❌'}")
    
    # Show actual values (masked for security)
    if email_user:
        print(f"\n📋 EMAIL DETAILS:")
        print(f"  User: {email_user}")
        print(f"  Password length: {len(email_password) if email_password else 0}")
        print(f"  ZIP Password length: {len(zip_password) if zip_password else 0}")

if __name__ == "__main__":
    check_environment()

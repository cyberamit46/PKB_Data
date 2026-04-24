#!/usr/bin/env python3
"""
Check if preset passwords are properly configured
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
env_path = Path('.') / 'Resources' / '.env'
load_dotenv(dotenv_path=env_path)

print("=== Password Configuration Check ===")
print()

cams_password = os.getenv('CAMS_ZIP_PASSWORD')
kfin_password = os.getenv('KFIN_ZIP_PASSWORD')

print(f"CAMS_ZIP_PASSWORD: {repr(cams_password)}")
print(f"KFIN_ZIP_PASSWORD: {repr(kfin_password)}")
print()

if not cams_password:
    print("CAMS password is missing or empty.")
    print("Please add it to Resources/.env like this:")
    print("CAMS_ZIP_PASSWORD=your_cams_password")
    print()

if not kfin_password:
    print("KFIN password is missing or empty.")
    print("Please add it to Resources/.env like this:")
    print("KFIN_ZIP_PASSWORD=your_kfin_password")
    print()

if cams_password and kfin_password:
    print("Both passwords are configured!")
else:
    print("Please update the Resources/.env file with the actual passwords.")
    print("Then run this script again to verify.")

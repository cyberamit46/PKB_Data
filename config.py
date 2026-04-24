"""
Configuration and Constants for PKB Data Fortress
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
env_path = Path(__file__).parent / "Resources" / ".env"
load_dotenv(dotenv_path=env_path)

# ============================================================================
# ENVIRONMENT & PATHS
# ============================================================================

PROJECT_ROOT = Path(__file__).parent
RESOURCES_DIR = PROJECT_ROOT / "Resources"
LOGS_DIR = PROJECT_ROOT / "logs"

# Ensure directories exist (with parents=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================================
# SUPABASE CONFIGURATION
# ============================================================================

SUPABASE_URL = os.getenv('SUPABASE_URL')
SUPABASE_KEY = os.getenv('SUPABASE_KEY')

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("SUPABASE_URL and SUPABASE_KEY must be set in .env")

# ============================================================================
# EMAIL CONFIGURATION
# ============================================================================

# Gmail/Outlook IMAP settings
IMAP_HOST = os.getenv('IMAP_HOST', 'imap.gmail.com')
IMAP_PORT = int(os.getenv('IMAP_PORT', 993))
IMAP_EMAIL = os.getenv('IMAP_EMAIL')
IMAP_PASSWORD = os.getenv('IMAP_PASSWORD')

# Email search parameters
EMAIL_SEARCH_DAYS = int(os.getenv('EMAIL_SEARCH_DAYS', 7))  # Search last 7 days
EMAIL_BATCH_SIZE = int(os.getenv('EMAIL_BATCH_SIZE', 10))  # Process 10 emails at a time

# ============================================================================
# DATA SOURCES
# ============================================================================

SUPPORTED_DATA_SOURCES = ['CAMS', 'KFintech']

DATA_SOURCE_CONFIG = {
    'CAMS': {
        'sender_domain': '@camsonline.com',
        'imap_label': 'CAMS',
        'expected_subjects': [
            'Mailback Report',
            'Portfolio Statement',
            'Holdings Report',
            'Transaction Report'
        ],
        'zip_password': os.getenv('CAMS_ZIP_PASSWORD', ''),  # Add CAMS preset password
        'file_type': 'zip'  # CAMS sends ZIP attachments
    },
    'KFintech': {
        'sender_domain': '@kfintech.com',
        'imap_label': 'KFintech',
        'expected_subjects': [
            'eMail Report',
            'Portfolio Statement',
            'Holdings Report',
            'eKYC Mailback'
        ],
        'zip_password': os.getenv('KFIN_ZIP_PASSWORD', ''),  # Add KFIN preset password
        'file_type': 'link'  # KFIN sends download links
    }
}

# ============================================================================
# SCHEDULER CONFIGURATION
# ============================================================================

# Schedule: Every day at 12:05 AM IST
# IST (UTC+5:30) = UTC time - 5:30
# 12:05 AM IST = 6:35 PM UTC (previous day)
# For simplicity, we use: Every day at 00:05 using APScheduler's timezone support

SCHEDULER_CONFIG = {
    'trigger': 'cron',
    'hour': 0,
    'minute': 5,
    'timezone': 'Asia/Kolkata',  # IST timezone
}

# Alternative: Every 24 hours at 12:05 AM IST
SCHEDULER_INTERVAL = {
    'hours': 24,
    'start_date': None,  # Will be set at runtime
}

# ============================================================================
# LOGGING CONFIGURATION
# ============================================================================

LOG_FILE = LOGS_DIR / 'sync.log'
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
LOG_TO_CONSOLE = os.getenv('LOG_TO_CONSOLE', 'True').lower() == 'true'
LOG_TO_FILE = os.getenv('LOG_TO_FILE', 'True').lower() == 'true'

# ============================================================================
# PROCESSING CONFIGURATION
# ============================================================================

# ZIP extraction
ZIP_EXTRACTION_TIMEOUT = int(os.getenv('ZIP_EXTRACTION_TIMEOUT', 30))  # seconds
TEMP_DIR = os.getenv('TEMP_DIR', '/tmp/pkb_fortress')

# Transaction batch processing
TRANSACTION_BATCH_SIZE = int(os.getenv('TRANSACTION_BATCH_SIZE', 50))
BATCH_INSERT_ENABLED = os.getenv('BATCH_INSERT_ENABLED', 'True').lower() == 'true'

# Retry configuration
MAX_RETRIES = int(os.getenv('MAX_RETRIES', 3))
RETRY_DELAY_SECONDS = int(os.getenv('RETRY_DELAY_SECONDS', 5))

# ============================================================================
# VALIDATION & BUSINESS RULES
# ============================================================================

# Minimum required fields for validation
REQUIRED_INVESTOR_FIELDS = ['pan', 'name', 'email']
REQUIRED_FOLIO_FIELDS = ['folio_number', 'amc_name', 'pan']
REQUIRED_TRANSACTION_FIELDS = [
    'folio', 'transaction_date', 'amount', 'units', 'nav', 
    'transaction_type', 'rta_ref_number', 'transaction_hash'
]

# PAN validation pattern (AAAPL1234A)
PAN_PATTERN = r'^[A-Z]{5}[A-Z0-9]{4}[A-Z]$'

# Transaction type validation
VALID_TRANSACTION_TYPES = {
    'Purchase', 'Redemption', 'SIP', 'STP', 'Switch',
    'Dividend Reinvestment', 'Bonus', 'Dividend Payout', 'Split', 'Merger'
}

# ============================================================================
# RUN MODES
# ============================================================================

RUN_MODE = os.getenv('RUN_MODE', 'production')  # 'development', 'test', 'production'

if RUN_MODE == 'development':
    EMAIL_SEARCH_DAYS = 1  # Only search last 1 day in dev
    BATCH_INSERT_ENABLED = False  # Insert one at a time for debugging
    LOG_LEVEL = 'DEBUG'
    LOG_TO_CONSOLE = True
elif RUN_MODE == 'test':
    EMAIL_SEARCH_DAYS = 1
    BATCH_INSERT_ENABLED = False
    LOG_LEVEL = 'DEBUG'
    LOG_TO_CONSOLE = True

# ============================================================================
# FEATURE FLAGS
# ============================================================================

ENABLE_EMAIL_DEDUPLICATION = os.getenv('ENABLE_EMAIL_DEDUPLICATION', 'True').lower() == 'true'
ENABLE_TRANSACTION_HASHING = os.getenv('ENABLE_TRANSACTION_HASHING', 'True').lower() == 'true'
ENABLE_AUTO_SCHEDULER = os.getenv('ENABLE_AUTO_SCHEDULER', 'False').lower() == 'true'  # Set to True for production
ENABLE_EMAIL_FETCHER = os.getenv('ENABLE_EMAIL_FETCHER', 'True').lower() == 'true'
ENABLE_FILE_PROCESSING = os.getenv('ENABLE_FILE_PROCESSING', 'True').lower() == 'true'

# ============================================================================
# API ENDPOINTS (for future use)
# ============================================================================

SUPABASE_REST_ENDPOINT = f"{SUPABASE_URL}/rest/v1"

# ============================================================================
# PERFORMANCE TUNING
# ============================================================================

# Connection pooling
CONNECTION_POOL_SIZE = int(os.getenv('CONNECTION_POOL_SIZE', 5))

# Timeout settings
REQUEST_TIMEOUT_SECONDS = int(os.getenv('REQUEST_TIMEOUT_SECONDS', 30))
LONG_OPERATION_TIMEOUT_SECONDS = int(os.getenv('LONG_OPERATION_TIMEOUT_SECONDS', 300))

# ============================================================================
# DEBUG & MONITORING
# ============================================================================

DEBUG_MODE = os.getenv('DEBUG_MODE', 'False').lower() == 'true'
VERBOSE_LOGGING = os.getenv('VERBOSE_LOGGING', 'False').lower() == 'true'

# Enable SQL query logging in development
LOG_SQL_QUERIES = RUN_MODE == 'development'

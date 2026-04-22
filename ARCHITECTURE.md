# PKB Data Fortress - Complete Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────┐
│  PKB Data Fortress - Module 1 (Python Backend)         │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  INPUT SOURCES:           PROCESSING PIPELINE:         │
│  ┌─────────────────┐      ┌──────────────────┐        │
│  │ Gmail/Outlook   │─────→│ EmailFetcher     │        │
│  │ (IMAP)          │      │ (email_fetcher.py)       │
│  └─────────────────┘      │                  │        │
│                           │ • Search emails  │        │
│       ↓ ↓ ↓ ↓             │ • Filter msgs    │        │
│  CAMS/KFintech Emails      │ • Download ZIPs  │        │
│  "Mailback Reports"        └────────┬─────────┘        │
│                                     ↓                  │
│                            ┌──────────────────┐        │
│                            │ FileProcessor    │        │
│                            │ (file_processor.py)       │
│                            │                  │        │
│                            │ • Unzip (pyzipper)        │
│                            │ • Parse DBF files│        │
│                            │ • Extract holdings        │
│                            │ • Extract trans  │        │
│                            └────────┬─────────┘        │
│                                     ↓                  │
│                            ┌──────────────────┐        │
│                            │ DataNormalizer   │        │
│                            │ (data_normalizer)│        │
│                            │                  │        │
│                            │ • Map fields     │        │
│                            │ • Generate hash  │        │
│                            │ • Validate data  │        │
│                            │ • Create models  │        │
│                            └────────┬─────────┘        │
│                                     ↓                  │
│                            ┌──────────────────┐        │
│                            │ SupabaseService  │        │
│                            │ (db_service.py)  │        │
│                            │                  │        │
│                            │ REST API calls   │        │
│                            │ UPSERT with      │        │
│                            │ idempotency hash │        │
│                            └────────┬─────────┘        │
│                                     ↓                  │
│     ┌─────────────────────────────────────────────┐   │
│     │          SUPABASE              │            │   │
│     ├─────────────────────────────────┴──────────┤   │
│     │  PostgreSQL Database                        │   │
│     │  ┌────────────────────────────────────────┐ │   │
│     │  │ investor_profiles (PAN, name, email)   │ │   │
│     │  │ folios (folio_number, amc_name, pan)   │ │   │
│     │  │ portfolio_holdings (holdings snapshot) │ │   │
│     │  │ portfolio_transactions (100% unique)   │ │   │
│     │  │ email_sync_log (email dedup log)       │ │   │
│     │  │ sync_config (encrypted passwords)      │ │   │
│     │  └────────────────────────────────────────┘ │   │
│     └─────────────────────────────────────────────┘   │
│                                                         │
│  SCHEDULER (APScheduler):                             │
│  └─ Daily 12:05 AM IST trigger                        │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## Data Flow with Idempotency Example

### Scenario: Processing CAMS Mailback Report

**Email Structure:**
```
From: investor@example.com
To: CAMS
Subject: "Mailback Report - Folio ABC001"
Attachment: "Investor_Mailback_20240115.zip" (password = PAN)

Inside ZIP:
├── Investor_Mailback_20240115.dbf  (Holdings snapshot)
└── Holdings_Transaction_20240115.dbf (Transaction history)
```

**Processing Flow (Idempotent):**

```
RUN 1 (Initial Processing):
─────────────────────────
1. EmailFetcher fetches email from CAMS
   ├─ Generates email_uid = "Gmail.XYZ@mail.google.com"
   ├─ Logs to email_sync_log table
   └─ Downloads ZIP → decrypt with PAN

2. FileProcessor opens ZIP
   ├─ Reads Investor_Mailback_20240115.dbf
   ├─ Reads Holdings_Transaction_20240115.dbf
   └─ Maps DBF fields to Python dicts

3. DataNormalizer processes each transaction
   ├─ Transaction: TXN001, Folio ABC001, 2024-01-15, Rs5000
   ├─ Generates hash = SHA256("TXN001" + "ABC001" + "2024-01-15" + "5000.00")
   ├─ hash = "a1b2c3d4e5f6..."
   └─ Input to SupabaseService

4. SupabaseService.upsert_transaction()
   ├─ Calls Supabase REST API via HTTPS
   ├─ INSERT with UNIQUE hash constraint
   └─ Database stores 1 record

RESULT: Database has 1 transaction
────────────────────────────────────

RUN 2 (Email fetcher runs again 1 hour later):
──────────────────────────────────────────────
1. EmailFetcher checks inbox
   ├─ Same email still there
   ├─ Checks: is_email_processed("Gmail.XYZ@mail.google.com")?
   └─ YES → Skip this email, don't download again

2. No file download, no processing
3. No REST API call

RESULT: Database still has 1 transaction (no duplicates)
├─ Guaranteed by email_sync_log deduplication
└─ AND transaction_hash UNIQUE constraint (belt + suspenders)

RESULT: Database still has 1 transaction
────────────────────────────────────────

RUN 3 (Schedule runs next morning):
──────────────────────────────────────
1. EmailFetcher searches with new date filter
2. OLD email not in new search results
3. NEW email from today arrives
4. NEW email processed → NEW transactions with different hashes
5. Database inserts new records

FINAL RESULT:
─────────────
✓ Original transaction: 1 record
✓ New transactions: N records
✓ Total duplicates: 0
✓ Data integrity: 100% guaranteed
```

---

## Directory Structure

```
/workspaces/PKB_Data/
├── schema-simple.sql              ← Run in Supabase SQL Editor (one-time)
├── requirements.txt               ← pip install -r requirements.txt
├── .env                          ← Supabase credentials (NEVER commit)
├── SETUP.md                      ← Setup instructions
├── ARCHITECTURE.md               ← This file
├── DATA_STORAGE_SOLUTION.md      ← REST API deep-dive
│
├── src/
│   ├── __init__.py
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py            ← Pydantic data models
│   │                              (InvestorProfile, Folio, Transaction, etc)
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   ├── db_service.py          ← SupabaseService (REST API CRUD)
│   │   ├── email_fetcher.py       ← EmailFetcher (IMAP client)  [Step 2]
│   │   ├── file_processor.py      ← FileProcessor (ZIP/DBF)      [Step 3]
│   │   └── data_normalizer.py     ← DataNormalizer (mapping)     [Step 4]
│   │
│   └── utils/
│       ├── __init__.py
│       ├── constants.py           ← Field mappings, regex patterns
│       ├── crypto.py              ← Password encryption (Fernet)
│       └── logger.py              ← Structured logging
│
├── main.py                        ← Entry point + APScheduler  [Step 5]
├── example_data_storage.py        ← Working example
└── README.md                      ← Project overview
```

---

## Technology Stack & Rationale

| Component | Technology | Why |
|-----------|-----------|-----|
| **Backend Language** | Python 3.10+ | MutualFund data processing, simple to deploy |
| **Database** | Supabase PostgreSQL | Firebase-like simplicity + SQL power |
| **Database Access** | REST API (HTTPS) | Firewalls block port 5432, but HTTPS always works |
| **Email** | imaplib (built-in) | Support Gmail + Outlook IMAP, no extra deps |
| **ZIP Extraction** | pyzipper | AES-256 encryption support (CAMS/KFin standard) |
| **DBF Parsing** | dbfread | Converts CAMS/KFin .dbf files to Python dicts |
| **Data Validation** | Pydantic | Type hints + automatic validation |
| **Scheduling** | APScheduler | Cron-like syntax for 12:05 AM IST daily run |
| **Idempotency** | SHA256 Hash | Deterministic, guaranteed unique per transaction |

---

## Idempotency Mechanism

### Why It Matters
Financial data CANNOT have duplicates:
- Duplicate transaction = wrong portfolio value
- Duplicate holding = wrong asset allocation
- Duplicate transaction = audit trail corruption

### How It Works

**Level 1: Email Deduplication**
```
email_sync_log table:
┌─────────────┬──────────────────┬─────────────┐
│ id          │ email_uid        │ synced_at   │
├─────────────┼──────────────────┼─────────────┤
│ 1           │ Gmail.XYZ123     │ 2024-01-15  │
│ 2           │ Gmail.ABC456     │ 2024-01-15  │
└─────────────┴──────────────────┴─────────────┘

Before fetching: is_email_processed(email_uid)?
├─ YES → Skip download & processing
└─ NO → Proceed
```

**Level 2: Transaction Deduplication**
```
portfolio_transactions table:
┌────┬──────────┬────────────┬───────────┬─────────┬──────────────────────┐
│ id │ folio    │ date       │ amount    │ units   │ transaction_hash     │
├────┼──────────┼────────────┼───────────┼─────────┼──────────────────────┤
│ 1  │ ABC001   │ 2024-01-15 │ 5000.00   │ 10.5    │ a1b2c3d4...UNIQUE!   │
│ 2  │ ABC001   │ 2024-01-20 │ 10000.00  │ 21.0    │ e5f6g7h8...UNIQUE!   │
└────┴──────────┴────────────┴───────────┴─────────┴──────────────────────┘

Hash formula: SHA256(RTA_REF + FOLIO + DATE + AMOUNT)
├─ Same data = same hash
├─ Different data = different hash
└─ UNIQUE constraint = automatic duplicate rejection
```

**Belt & Suspenders Approach:**
```
Email sent → EmailFetcher
    ↓
is_email_processed? (Level 1)
    ├─ YES → Stop here ✓
    └─ NO ↓
Process email → FileProcessor → DataNormalizer
    ↓
upsert_transaction(hash) (Level 2)
    ├─ New hash → Insert ✓
    └─ Existing hash → Ignore (UNIQUE constraint)
```

---

## Step-by-Step Implementation Status

### ✅ COMPLETED

**Step 1: Database Schema**
- 6 tables designed with proper PKs, FKs, indexes
- RLS policies for multi-tenant security
- Auto-update triggers on timestamps
- Idempotency hash constraints
- File: schema-simple.sql (ready to run)

**Python Project Setup**
- Virtual environment (.venv) configured
- Requirements.txt with all dependencies
- Pydantic data models (validation rules included)
- SupabaseService with full CRUD via REST API
- Singleton pattern for database connection
- Comprehensive documentation

### 🔄 IN PROGRESS

**User Action Required:**
1. Copy schema-simple.sql content
2. Paste into Supabase SQL Editor
3. Click "Run"
4. Verify 6 tables appear in dashboard

### ⏳ PENDING (Next Steps)

**Step 2: Email Fetcher Service**
- File: src/services/email_fetcher.py
- Functionality:
  - IMAP connection to Gmail/Outlook
  - Search for CAMS/KFintech emails
  - Download ZIP attachments
  - Log processed emails to prevent re-fetching

**Step 3: File Processing Service**
- File: src/services/file_processor.py
- Functionality:
  - Unzip with password (PAN as default)
  - Parse .dbf files using dbfread
  - Extract holdings and transactions
  - Returns normalized Python dicts

**Step 4: Data Normalization**
- File: src/services/data_normalizer.py
- Functionality:
  - Map CAMS fields to schema
  - Map KFin fields to schema
  - Generate transaction hashes
  - Create Pydantic model instances
  - Call db_service for REST API insertion

**Step 5: Automation & Entry Point**
- File: main.py
- Functionality:
  - APScheduler configured for 12:05 AM IST daily
  - Manual requestHistoricalData() function
  - Error handling with notifications
  - Comprehensive audit logging

---

## Network Architecture

### Problem: Port 5432 Blocked

```
Direct DB Connection (DOESN'T WORK):
Codespace → Port 5432 → PostgreSQL
           ├─ Firewall blocks external port 5432
           └─ Connection timeout ✗

REST API Connection (WORKS):
Codespace → HTTPS/Port 443 → Supabase SDK → REST Endpoints → PostgreSQL
           ├─ Standard web traffic (always allowed)
           └─ Supabase REST API translates to SQL ✓
```

### Why REST API Works

1. **REST API uses standard HTTPS (port 443)**
   - Every codespace has outbound HTTPS access
   - Used by npm, pip, curl, wget
   - Firewalls always allow it

2. **Supabase SDK handles translation**
   ```python
   # You call Python REST API:
   supabase.table('transactions').insert({...}).execute()
   
   # SDK translates to REST call:
   POST https://project.supabase.co/rest/v1/transactions
   
   # Supabase REST service translates to SQL:
   INSERT INTO transactions VALUES (...)
   
   # PostgreSQL executes
   ```

3. **No special configuration needed**
   - Just `pip install supabase`
   - Standard authentication (API key)
   - Automatic connection pooling

---

## Database Schema Summary

### 6 Tables

```sql
investor_profiles (PAN as PK)
├─ PAN, name, email, phone
├─ kyc_status, aadhar_hash
├─ created_at, updated_at
└─ UNIQUE(email)

folios (folio_id as PK)
├─ folio_number, amc_name, amc_code, pan (FK)
├─ account_status, data_source
├─ created_at, updated_at
└─ UNIQUE(folio_number, amc_code)

portfolio_holdings (holding_id as PK)
├─ folio_id (FK), scheme_name, scheme_code, isin
├─ current_units, current_value, nav, currency
├─ tax_lot tracking, cost basis
├─ created_at, updated_at, snapshot_date
└─ INDEX(folio_id), UNIQUE(folio_id, isin, snapshot_date)

portfolio_transactions (transaction_id as PK)
├─ folio_id (FK), transaction_date, transaction_type
├─ amount, units, nav, scheme_name, isin
├─ rta_ref_number, transaction_hash
├─ status, data_source, created_at, updated_at
└─ UNIQUE(transaction_hash) ← Idempotency guarantee

email_sync_log (sync_id as PK)
├─ folio_id (FK), email_uid, subject, sender
├─ attachment_info, synced_at
├─ status, message
└─ UNIQUE(email_uid)

sync_config (config_id as PK)
├─ folio_id (FK), email_address
├─ password_encrypted, amc_provider (CAMS/KFin)
├─ is_active, last_sync_at
└─ created_at, updated_at
```

---

## Example Usage

### Run the Example

```bash
cd /workspaces/PKB_Data

# Set up Python environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Create .env with Supabase credentials
echo "SUPABASE_URL=https://XXX.supabase.co" > .env
echo "SUPABASE_KEY=eyJXX..." >> .env

# Run example
python example_data_storage.py
```

### Expected Output

```
================================================================================
🚀 PKB Data Fortress - Data Storage Example
================================================================================

1️⃣  VERIFY CONNECTION (Via HTTPS REST API)
────────────────────────────────────────────────────────────────────────────────
✓ Connected to Supabase via REST API (HTTPS)
✓ No port 5432 bottleneck - using standard web traffic

2️⃣  CREATE INVESTOR PROFILE
────────────────────────────────────────────────────────────────────────────────
Creating investor: ABCDE1234F - John Doe
✓ Investor stored to Supabase via REST API

[... more output ...]

✅ SUMMARY
================================================================================
✓ Data storage works via Supabase REST API (HTTPS)
✓ No port 5432 bottleneck - uses standard web traffic
✓ Transactions are idempotent via SHA256 hash
✓ Same transaction 100x = 1 database record
✓ Different transactions = different hashes = multiple records
✓ Email fetcher can run repeatedly without duplicating data
✓ Guaranteed ACID compliance via Supabase PostgreSQL
```

---

## What's Next?

1. **[CRITICAL]** Run schema-simple.sql in Supabase SQL Editor
2. Verify 6 tables appear in Supabase dashboard
3. Run `example_data_storage.py` to test REST API
4. Confirm: "✓ Connected to Supabase via REST API"
5. Start Step 2: Email Fetcher Service

---

## Glossary

| Term | Meaning |
|------|---------|
| **Idempotency** | Running operation N times = same result as running once |
| **UPSERT** | Update if exists, Insert if not |
| **RLS** | Row-Level Security (database-level access control) |
| **RTA Reference** | Regulatory Trail Authority reference number from CAMS/KFin |
| **ISIN** | International Securities Identification Number (unique scheme ID) |
| **AUM** | Assets Under Management |
| **NAV** | Net Asset Value (price per unit) |
| **Folio** | Investment account number with a single AMC |
| **DBF** | dBASE file format (legacy db structure used by CAMS/KFin) |
| **APScheduler** | Advanced Python Scheduler (cron-like task scheduling) |
| **Supabase** | Firebase-like PostgreSQL backend-as-a-service |

---

## Support & Debugging

### Connection Issues

```python
# Test REST API connection:
python -c "from src.services.db_service import get_db_service; get_db_service().verify_connection()"

# Expected: ✓ Supabase REST API connection verified
```

### Schema Not Appearing

```bash
# Check in Supabase:
1. Go to SQL Editor
2. Run: SELECT table_name FROM information_schema.tables WHERE table_schema='public';
3. Should see: investor_profiles, folios, portfolio_holdings, etc.
```

### Environment Variables

```bash
# .env must have:
SUPABASE_URL=https://YOUR_PROJECT_ID.supabase.co
SUPABASE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...  # PUBLIC KEY only

# Find in Supabase dashboard:
1. Settings > API
2. Copy URL (Project URL)
3. Copy anon Key (public key, safe to use in frontend)
```

---

**Last Updated:** 2024-01-15  
**Version:** 1.0  
**Status:** Ready for Step 1 Schema Execution

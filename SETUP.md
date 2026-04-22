# 🚀 PaiseKaBhoot.com - Module 1: The Data Fortress

## Database Setup Instructions

### Step 1: Run the SQL Schema

**Option A: Via Supabase Dashboard (Recommended)**
1. Go to https://supabase.com/dashboard
2. Select your project: `bvumpeivbnghdyvlitwc`
3. Navigate to **SQL Editor** (left sidebar)
4. Click **"New query"**
5. Open file: [`schema.sql`](./schema.sql)
6. Copy entire contents and paste into SQL editor
7. Click **"Run"** (or press `Cmd+Enter` / `Ctrl+Enter`)
8. ✅ Wait for completion - you should see tables created

**Option B: Via psql Command Line** (if you have Supabase CLI)
```bash
supabase db push
```

### What Gets Created
✅ **6 Tables:**
- `investor_profiles` - PAN, Name, Email, KYC Status
- `folios` - Folio→PAN relationships
- `portfolio_holdings` - Current units & NAV
- `portfolio_transactions` - Full transaction history (with idempotency hash)
- `email_sync_log` - Email processing audit trail
- `sync_config` - User email credentials

✅ **Security:**
- Row Level Security (RLS) on all tables
- Auto-update triggers for timestamps
- Indexes for query performance

✅ **Idempotency:**
- `transaction_hash` (SHA256) prevents duplicate transactions

---

## Python Backend Architecture

### Prerequisites
```bash
python 3.10+
```

### Install Dependencies
```bash
cd /workspaces/PKB_Data
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Project Structure
```
PKB_Data/
├── schema.sql                 # Database schema
├── requirements.txt           # Python dependencies
├── config.py                  # Configuration & constants
├── main.py                    # Entry point & scheduler
│
├── services/
│   ├── __init__.py
│   ├── email_fetcher.py      # IMAP email handler
│   ├── file_processor.py     # ZIP extraction & DBF parsing
│   ├── data_normalizer.py    # DBF→Supabase mapping
│   └── db_service.py         # Supabase ORM
│
├── models/
│   ├── __init__.py
│   └── schemas.py            # Data models
│
└── logs/
    └── sync.log              # Sync logs
```

### Module Breakdown

#### **Step 2:** Email Fetcher Service
- Connects to Gmail/Outlook via IMAP
- Searches for CAMS/KFintech emails
- Downloads ZIP attachments
- Logs processed emails (prevents duplicates)

#### **Step 3:** File Processing  
- Unzips password-protected files (pyzipper)
- Reads DBF files (dbfread)
- Converts to Python dictionaries

#### **Step 4:** Data Normalization
- Maps DBF fields to Supabase schema
- Generates transaction hashes
- Upserts with idempotency

#### **Step 5:** Automation
- APScheduler for daily 12:05 AM IST runs
- Manual trigger via API endpoint

---

## Database Schema Summary

### investor_profiles
```
PAN (PK) | Name | Email | Phone | DOB | KYC | Data_Source | Created_at | Updated_at
```

### portfolio_transactions (CRITICAL)
```
ID (PK) | Folio | Date | Amount | Units | NAV | Type | RTA_Ref | HASH (UNIQUE) | Created_at
```
**HASH = SHA256(RTA_REF + FOLIO + DATE + AMOUNT)**

---

## Next: Step 2 - Email Fetcher Service

When ready, I will create:
1. ✅ Database setup (DONE - run schema.sql)
2. → Email fetcher with IMAP support
3. → File extraction & DBF parsing
4. → Data normalization & insertion
5. → APScheduler automation


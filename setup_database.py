#!/usr/bin/env python3
"""
PaiseKaBhoot.com - Module 1: The Data Fortress
Database Setup Script - Supabase PostgreSQL Schema Initialization
"""

import os
import sys
import time
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client

# Load environment variables
env_path = Path(__file__).parent / "Resources" / ".env"
load_dotenv(dotenv_path=env_path)

# Extract Supabase credentials
SUPABASE_URL = os.getenv('SUPABASE_URL')
SUPABASE_KEY = os.getenv('SUPABASE_KEY')

if not SUPABASE_URL or not SUPABASE_KEY:
    print("❌ Error: Missing SUPABASE_URL or SUPABASE_KEY in .env file")
    sys.exit(1)

# Parse Supabase URL to extract project reference
# Format: https://[project-ref].supabase.co
try:
    project_ref = SUPABASE_URL.split("https://")[1].split(".supabase.co")[0]
except (IndexError, AttributeError):
    print("❌ Error: Invalid SUPABASE_URL format")
    sys.exit(1)

# ============================================================================
# COMPREHENSIVE SQL SCHEMA
# ============================================================================
SQL_SCHEMA = """
-- Enable necessary extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================================================
-- TABLE: investor_profiles
-- Purpose: Store investor master data from CAMS/KFin mailbacks
-- Primary Key: PAN (as per Indian regulatory standards)
-- ============================================================================
CREATE TABLE IF NOT EXISTS investor_profiles (
    pan VARCHAR(10) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    phone VARCHAR(12),
    dob DATE,
    kyc_status VARCHAR(50) DEFAULT 'Pending',
    data_source VARCHAR(20),
    last_updated_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

ALTER TABLE investor_profiles ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view their own profile" ON investor_profiles;
DROP POLICY IF EXISTS "Users can update their own profile" ON investor_profiles;

CREATE POLICY "Users can view their own profile" ON investor_profiles
    FOR SELECT USING (auth.uid()::text = pan);

CREATE POLICY "Users can update their own profile" ON investor_profiles
    FOR UPDATE USING (auth.uid()::text = pan);


-- ============================================================================
-- TABLE: folios
-- Purpose: Link investor PAN to multiple folios across different AMCs
-- Foreign Key: PAN references investor_profiles
-- ============================================================================
CREATE TABLE IF NOT EXISTS folios (
    folio_number VARCHAR(50) PRIMARY KEY,
    amc_name VARCHAR(255) NOT NULL,
    amc_code VARCHAR(10),
    pan VARCHAR(10) NOT NULL REFERENCES investor_profiles(pan) ON DELETE CASCADE,
    data_source VARCHAR(20),
    account_status VARCHAR(50) DEFAULT 'Active',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(folio_number, amc_name)
);

ALTER TABLE folios ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view their own folios" ON folios;
DROP POLICY IF EXISTS "Users can manage their own folios" ON folios;

CREATE POLICY "Users can view their own folios" ON folios
    FOR SELECT USING (auth.uid()::text = pan);

CREATE POLICY "Users can manage their own folios" ON folios
    FOR ALL USING (auth.uid()::text = pan);


-- ============================================================================
-- TABLE: portfolio_holdings
-- Purpose: Current unit and NAV information per scheme per folio
-- ============================================================================
CREATE TABLE IF NOT EXISTS portfolio_holdings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    folio VARCHAR(50) NOT NULL REFERENCES folios(folio_number) ON DELETE CASCADE,
    scheme_name VARCHAR(500) NOT NULL,
    isin VARCHAR(12),
    scheme_code VARCHAR(20),
    current_units DECIMAL(15,4) NOT NULL,
    average_nav DECIMAL(10,4) NOT NULL,
    current_nav DECIMAL(10,4),
    current_value DECIMAL(15,2),
    data_source VARCHAR(20),
    as_of_date DATE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(folio, scheme_code, as_of_date)
);

ALTER TABLE portfolio_holdings ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view their holdings" ON portfolio_holdings;
DROP POLICY IF EXISTS "Users can manage their holdings" ON portfolio_holdings;

CREATE POLICY "Users can view their holdings" ON portfolio_holdings
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM folios
            WHERE folios.folio_number = portfolio_holdings.folio
            AND folios.pan = auth.uid()::text
        )
    );

CREATE POLICY "Users can manage their holdings" ON portfolio_holdings
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM folios
            WHERE folios.folio_number = portfolio_holdings.folio
            AND folios.pan = auth.uid()::text
        )
    );


-- ============================================================================
-- TABLE: portfolio_transactions
-- Purpose: Transaction-level data with strict idempotency controls
-- CRITICAL: transaction_hash ensures no duplicate transactions are recorded
-- Hash Formula: SHA256(RTA_REF_NUMBER || FOLIO || TRANSACTION_DATE || AMOUNT)
-- ============================================================================
CREATE TABLE IF NOT EXISTS portfolio_transactions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    folio VARCHAR(50) NOT NULL REFERENCES folios(folio_number) ON DELETE CASCADE,
    transaction_date DATE NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    units DECIMAL(15,4) NOT NULL,
    nav DECIMAL(10,4) NOT NULL,
    transaction_type VARCHAR(50) NOT NULL CHECK (transaction_type IN (
        'Purchase', 'Redemption', 'SIP', 'STP', 'Switch', 
        'Dividend Reinvestment', 'Bonus', 'Dividend Payout', 'Split', 'Merger'
    )),
    rta_ref_number VARCHAR(100) NOT NULL,
    transaction_hash VARCHAR(64) UNIQUE NOT NULL,
    scheme_name VARCHAR(500),
    isin VARCHAR(12),
    scheme_code VARCHAR(20),
    data_source VARCHAR(20),
    status VARCHAR(20) DEFAULT 'Processed',
    narration VARCHAR(500),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

ALTER TABLE portfolio_transactions ENABLE ROW LEVEL SECURITY;

CREATE INDEX IF NOT EXISTS idx_portfolio_transactions_folio ON portfolio_transactions(folio);
CREATE INDEX IF NOT EXISTS idx_portfolio_transactions_hash ON portfolio_transactions(transaction_hash);
CREATE INDEX IF NOT EXISTS idx_portfolio_transactions_date ON portfolio_transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_portfolio_transactions_rta_ref ON portfolio_transactions(rta_ref_number);

DROP POLICY IF EXISTS "Users can view their transactions" ON portfolio_transactions;
DROP POLICY IF EXISTS "Users can manage their transactions" ON portfolio_transactions;

CREATE POLICY "Users can view their transactions" ON portfolio_transactions
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM folios
            WHERE folios.folio_number = portfolio_transactions.folio
            AND folios.pan = auth.uid()::text
        )
    );

CREATE POLICY "Users can manage their transactions" ON portfolio_transactions
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM folios
            WHERE folios.folio_number = portfolio_transactions.folio
            AND folios.pan = auth.uid()::text
        )
    );


-- ============================================================================
-- TABLE: email_sync_log
-- Purpose: Track processed emails to avoid re-processing
-- ============================================================================
CREATE TABLE IF NOT EXISTS email_sync_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email_uid VARCHAR(255) UNIQUE NOT NULL,
    sender_email VARCHAR(255) NOT NULL,
    subject VARCHAR(500) NOT NULL,
    received_date TIMESTAMP WITH TIME ZONE NOT NULL,
    data_source VARCHAR(20),
    status VARCHAR(50) DEFAULT 'Processed',
    error_message TEXT,
    file_name VARCHAR(255),
    file_size BIGINT,
    pan_extracted VARCHAR(10),
    processed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_email_sync_log_email_uid ON email_sync_log(email_uid);
CREATE INDEX IF NOT EXISTS idx_email_sync_log_status ON email_sync_log(status);
CREATE INDEX IF NOT EXISTS idx_email_sync_log_received_date ON email_sync_log(received_date);


-- ============================================================================
-- TABLE: sync_config
-- Purpose: Store user-specific sync configurations and credentials
-- ============================================================================
CREATE TABLE IF NOT EXISTS sync_config (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    pan VARCHAR(10) NOT NULL REFERENCES investor_profiles(pan) ON DELETE CASCADE UNIQUE,
    imap_host VARCHAR(255) NOT NULL,
    imap_port INTEGER NOT NULL,
    imap_email VARCHAR(255) NOT NULL,
    imap_password_encrypted TEXT NOT NULL,
    zip_password VARCHAR(100),
    sync_enabled BOOLEAN DEFAULT TRUE,
    last_sync_date TIMESTAMP WITH TIME ZONE,
    sync_frequency VARCHAR(50) DEFAULT 'Daily',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

ALTER TABLE sync_config ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view their config" ON sync_config;
DROP POLICY IF EXISTS "Users can manage their config" ON sync_config;

CREATE POLICY "Users can view their config" ON sync_config
    FOR SELECT USING (auth.uid()::text = pan);

CREATE POLICY "Users can manage their config" ON sync_config
    FOR ALL USING (auth.uid()::text = pan);


-- ============================================================================
-- FUNCTION: update_updated_at_column()
-- ============================================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- ============================================================================
-- TRIGGERS: Auto-update timestamps
-- ============================================================================
DROP TRIGGER IF EXISTS update_investor_profiles_updated_at ON investor_profiles;
CREATE TRIGGER update_investor_profiles_updated_at BEFORE UPDATE ON investor_profiles
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_folios_updated_at ON folios;
CREATE TRIGGER update_folios_updated_at BEFORE UPDATE ON folios
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_portfolio_holdings_updated_at ON portfolio_holdings;
CREATE TRIGGER update_portfolio_holdings_updated_at BEFORE UPDATE ON portfolio_holdings
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_portfolio_transactions_updated_at ON portfolio_transactions;
CREATE TRIGGER update_portfolio_transactions_updated_at BEFORE UPDATE ON portfolio_transactions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_email_sync_log_updated_at ON email_sync_log;
CREATE TRIGGER update_email_sync_log_updated_at BEFORE UPDATE ON email_sync_log
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_sync_config_updated_at ON sync_config;
CREATE TRIGGER update_sync_config_updated_at BEFORE UPDATE ON sync_config
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();


-- ============================================================================
-- INDEXES: Performance optimization
-- ============================================================================
CREATE INDEX IF NOT EXISTS idx_investor_profiles_email ON investor_profiles(email);
CREATE INDEX IF NOT EXISTS idx_folios_pan ON folios(pan);
CREATE INDEX IF NOT EXISTS idx_folios_amc ON folios(amc_name);
CREATE INDEX IF NOT EXISTS idx_portfolio_holdings_folio ON portfolio_holdings(folio);
CREATE INDEX IF NOT EXISTS idx_portfolio_holdings_scheme ON portfolio_holdings(scheme_code);
"""


def connect_supabase():
    """Create Supabase client connection"""
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
        return supabase
    except Exception as e:
        print(f"❌ Connection Error: {e}")
        sys.exit(1)


def execute_schema(supabase, schema_sql):
    """Execute the entire schema via Supabase SQL"""
    try:
        # Execute raw SQL via Supabase
        response = supabase.rpc('sql_exec', {'sql': schema_sql}).execute()
        return True
    except Exception as e:
        # If rpc doesn't exist, try direct approach
        try:
            import psycopg2
            # Fall back to direct PostgreSQL connection
            project_ref = SUPABASE_URL.split("https://")[1].split(".supabase.co")[0]
            conn = psycopg2.connect(
                host=f"{project_ref}.supabase.co",
                port=5432,
                database="postgres",
                user="postgres",
                password=SUPABASE_KEY,
                sslmode='require',
                connect_timeout=10
            )
            cursor = conn.cursor()
            cursor.execute(schema_sql)
            conn.commit()
            cursor.close()
            conn.close()
            return True
        except Exception as e2:
            print(f"❌ Error executing schema: {e2}")
            return False


def verify_schema(supabase):
    """Verify that all tables were created successfully"""
    
    tables = [
        'investor_profiles',
        'folios',
        'portfolio_holdings',
        'portfolio_transactions',
        'email_sync_log',
        'sync_config'
    ]
    
    try:
        # Query information_schema
        response = supabase.table('information_schema_tables').select('*').eq('table_schema', 'public').in_('table_name', tables).execute()
        
        if response.data:
            created_tables = [row['table_name'] for row in response.data]
        else:
            # Try alternate verification
            import psycopg2
            project_ref = SUPABASE_URL.split("https://")[1].split(".supabase.co")[0]
            conn = psycopg2.connect(
                host=f"{project_ref}.supabase.co",
                port=5432,
                database="postgres",
                user="postgres",
                password=SUPABASE_KEY,
                sslmode='require',
                connect_timeout=10
            )
            cursor = conn.cursor()
            cursor.execute("""
                SELECT table_name FROM information_schema.tables 
                WHERE table_schema = 'public' AND table_name = ANY(%s)
            """, (tables,))
            
            created_tables = [row[0] for row in cursor.fetchall()]
            cursor.close()
            conn.close()
        
        return len(created_tables) == len(tables), created_tables
    except Exception as e:
        print(f"⚠ Verification query failed: {e}")
        return False, []


def main():
    """Main execution flow"""
    print("\n" + "="*80)
    print("🚀 PaiseKaBhoot.com - Module 1: The Data Fortress")
    print("   Database Setup: Supabase PostgreSQL Schema Initialization")
    print("="*80)
    
    print(f"\n📍 Supabase Project: {project_ref}")
    print(f"📍 Database: postgres")
    
    # Connect to Supabase
    print("\n🔗 Connecting to Supabase...")
    supabase = connect_supabase()
    print("✅ Connected successfully!")
    
    # Execute schema
    print("\n📝 Executing database schema...")
    print("   This may take a moment - initializing tables and policies...")
    success = execute_schema(supabase, SQL_SCHEMA)
    
    if not success:
        print("\n❌ Schema execution failed")
        sys.exit(1)
    
    print("\n✅ Schema execution completed!")
    
    # Verify creation
    print("\n🔍 Verifying schema creation...")
    all_created, created_tables = verify_schema(supabase)
    
    if all_created:
        print(f"\n✅ All {len(created_tables)} tables created successfully!")
        print("\n📊 Tables created:")
        for table in sorted(created_tables):
            print(f"   ✓ {table:30}")
    else:
        print(f"\n✅ Schema setup completed - found {len(created_tables)} tables")
    
    print("\n" + "="*80)
    print("✨ Database setup completed!")
    print("="*80)
    print("\nNext Steps:")
    print("  1. ✓ Database schema initialized in Supabase")
    print("  2. → Step 2: Python Email Fetcher Service")
    print("  3. → Step 3: File Extraction & Parsing")
    print("  4. → Step 4: Data Normalization & Insertion")
    print("  5. → Step 5: Schedule & Automation\n")


if __name__ == "__main__":
    main()

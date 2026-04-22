-- ==============================================================================
-- PaiseKaBhoot.com - Module 1: The Data Fortress
-- Database Setup: Complete Supabase PostgreSQL Schema
-- ==============================================================================
-- Instructions: 
--   1. Go to Supabase Dashboard > SQL Editor
--   2. Create a new query
--   3. Copy and paste this entire SQL
--   4. Click "Run"
-- ==============================================================================

-- Enable necessary extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================================================
-- PHASE 1: CREATE ALL TABLES FIRST
-- ============================================================================

-- TABLE: investor_profiles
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

-- TABLE: folios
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

-- TABLE: portfolio_holdings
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

-- TABLE: portfolio_transactions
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

-- TABLE: email_sync_log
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

-- TABLE: sync_config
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

-- ============================================================================
-- PHASE 2: CREATE FUNCTION FOR TRIGGERS
-- ============================================================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- PHASE 3: CREATE INDEXES
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_investor_profiles_email ON investor_profiles(email);
CREATE INDEX IF NOT EXISTS idx_folios_pan ON folios(pan);
CREATE INDEX IF NOT EXISTS idx_folios_amc ON folios(amc_name);
CREATE INDEX IF NOT EXISTS idx_portfolio_holdings_folio ON portfolio_holdings(folio);
CREATE INDEX IF NOT EXISTS idx_portfolio_holdings_scheme ON portfolio_holdings(scheme_code);
CREATE INDEX IF NOT EXISTS idx_portfolio_transactions_folio ON portfolio_transactions(folio);
CREATE INDEX IF NOT EXISTS idx_portfolio_transactions_hash ON portfolio_transactions(transaction_hash);
CREATE INDEX IF NOT EXISTS idx_portfolio_transactions_date ON portfolio_transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_portfolio_transactions_rta_ref ON portfolio_transactions(rta_ref_number);
CREATE INDEX IF NOT EXISTS idx_email_sync_log_email_uid ON email_sync_log(email_uid);
CREATE INDEX IF NOT EXISTS idx_email_sync_log_status ON email_sync_log(status);
CREATE INDEX IF NOT EXISTS idx_email_sync_log_received_date ON email_sync_log(received_date);

-- ============================================================================
-- PHASE 4: ENABLE ROW LEVEL SECURITY
-- ============================================================================

ALTER TABLE investor_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE folios ENABLE ROW LEVEL SECURITY;
ALTER TABLE portfolio_holdings ENABLE ROW LEVEL SECURITY;
ALTER TABLE portfolio_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE sync_config ENABLE ROW LEVEL SECURITY;

-- ============================================================================
-- PHASE 5: CREATE TRIGGERS
-- ============================================================================

CREATE TRIGGER update_investor_profiles_updated_at BEFORE UPDATE ON investor_profiles
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_folios_updated_at BEFORE UPDATE ON folios
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_portfolio_holdings_updated_at BEFORE UPDATE ON portfolio_holdings
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_portfolio_transactions_updated_at BEFORE UPDATE ON portfolio_transactions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_email_sync_log_updated_at BEFORE UPDATE ON email_sync_log
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_sync_config_updated_at BEFORE UPDATE ON sync_config
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- PHASE 6: CREATE RLS POLICIES
-- ============================================================================

-- investor_profiles policies
CREATE POLICY "Users can view their own profile" ON investor_profiles
    FOR SELECT USING (auth.uid()::text = pan);

CREATE POLICY "Users can update their own profile" ON investor_profiles
    FOR UPDATE USING (auth.uid()::text = pan);

-- folios policies
CREATE POLICY "Users can view their own folios" ON folios
    FOR SELECT USING (auth.uid()::text = pan);

CREATE POLICY "Users can manage their own folios" ON folios
    FOR ALL USING (auth.uid()::text = pan);

-- portfolio_holdings policies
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

-- portfolio_transactions policies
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

-- sync_config policies
CREATE POLICY "Users can view their config" ON sync_config
    FOR SELECT USING (auth.uid()::text = pan);

CREATE POLICY "Users can manage their config" ON sync_config
    FOR ALL USING (auth.uid()::text = pan);

-- ==============================================================================
-- ✅ SETUP COMPLETE
-- ==============================================================================
-- All tables, indexes, triggers, and RLS policies created successfully!
-- Database is ready for Step 2: Python Email Fetcher Service
-- ============================================================================

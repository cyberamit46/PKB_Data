-- ==============================================================================
-- PaiseKaBhoot.com - Module 1: The Data Fortress
-- SIMPLIFIED SCHEMA - No Transactions (Supabase-Compatible)
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- PHASE 1: Create all tables WITHOUT foreign key constraints
-- No transactions - execute individually for Supabase compatibility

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

CREATE TABLE IF NOT EXISTS folios (
    folio_number VARCHAR(50) PRIMARY KEY,
    amc_name VARCHAR(255) NOT NULL,
    amc_code VARCHAR(10),
    pan VARCHAR(10) NOT NULL,
    data_source VARCHAR(20),
    account_status VARCHAR(50) DEFAULT 'Active',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(folio_number, amc_name)
);

CREATE TABLE IF NOT EXISTS portfolio_holdings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    folio VARCHAR(50) NOT NULL,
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

CREATE TABLE IF NOT EXISTS portfolio_transactions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    folio VARCHAR(50) NOT NULL,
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

CREATE TABLE IF NOT EXISTS sync_config (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    pan VARCHAR(10) NOT NULL UNIQUE,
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

-- PHASE 2: Create trigger function (after all tables exist)
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- PHASE 5: Create triggers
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

-- PHASE 6: Skip RLS for now (will add via separate admin command)
-- RLS policies will be created after schema is stable

-- ✅ Schema setup complete!
-- All tables created with idempotent design
-- Triggers configured for auto-update timestamps
-- RLS policies can be added separately once schema is confirmed stable

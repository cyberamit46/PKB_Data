-- AMFI Daily NAVs Table Migration
-- Create table for storing daily NAV data from AMFI

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create daily_navs table
CREATE TABLE IF NOT EXISTS daily_navs (
    id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
    scheme_code TEXT NOT NULL,
    isin_growth TEXT,
    scheme_name TEXT NOT NULL,
    nav DECIMAL(10,4) NOT NULL,
    date DATE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    -- Unique constraint to prevent duplicate NAVs for same scheme on same day
    UNIQUE(scheme_code, date)
);

-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_daily_navs_scheme_code ON daily_navs(scheme_code);
CREATE INDEX IF NOT EXISTS idx_daily_navs_date ON daily_navs(date);
CREATE INDEX IF NOT EXISTS idx_daily_navs_scheme_date ON daily_navs(scheme_code, date);

-- Enable Row Level Security (RLS)
ALTER TABLE daily_navs ENABLE ROW LEVEL SECURITY;

-- Create policy for public SELECT access (read-only for everyone)
CREATE POLICY "Public SELECT access to daily_navs" ON daily_navs
    FOR SELECT USING (true);

-- Note: No INSERT/UPDATE policies for public users
-- Only authenticated users with service role key can INSERT/UPDATE

-- Add comments for documentation
COMMENT ON TABLE daily_navs IS 'Daily NAV data from AMFI (Association of Mutual Funds in India)';
COMMENT ON COLUMN daily_navs.id IS 'Primary key (UUID)';
COMMENT ON COLUMN daily_navs.scheme_code IS 'AMFI scheme code (unique per scheme)';
COMMENT ON COLUMN daily_navs.isin_growth IS 'ISIN code for growth option';
COMMENT ON COLUMN daily_navs.scheme_name IS 'Full scheme name';
COMMENT ON COLUMN daily_navs.nav IS 'Net Asset Value per unit';
COMMENT ON COLUMN daily_navs.date IS 'Date of NAV (YYYY-MM-DD format)';
COMMENT ON COLUMN daily_navs.updated_at IS 'Last update timestamp';

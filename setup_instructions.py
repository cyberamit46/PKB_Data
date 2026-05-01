#!/usr/bin/env python3
"""
Setup Instructions for Historical Data Processing
"""

def print_setup_instructions():
    """Print setup instructions for historical data processing"""
    
    print("🔧 SETUP INSTRUCTIONS FOR HISTORICAL DATA PROCESSING")
    print("=" * 70)
    
    print("\n📋 STEP 1: CREATE HISTORICAL_NAVS TABLE IN SUPABASE")
    print("Go to your Supabase dashboard and execute this SQL:")
    print("\n" + "="*70)
    
    sql = """
    CREATE TABLE IF NOT EXISTS historical_navs (
        id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
        scheme_code VARCHAR(50) NOT NULL,
        isin VARCHAR(50),
        nav_date DATE NOT NULL,
        nav_price DECIMAL(10,4) NOT NULL,
        created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
        updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
        UNIQUE(scheme_code, nav_date)
    );

    -- Add indexes for better performance
    CREATE INDEX IF NOT EXISTS idx_historical_navs_scheme_code ON historical_navs(scheme_code);
    CREATE INDEX IF NOT EXISTS idx_historical_navs_nav_date ON historical_navs(nav_date);
    CREATE INDEX IF NOT EXISTS idx_historical_navs_scheme_date ON historical_navs(scheme_code, nav_date);

    -- Enable RLS
    ALTER TABLE historical_navs ENABLE ROW LEVEL SECURITY;

    -- Allow service role to bypass RLS
    CREATE POLICY IF NOT EXISTS "Service role full access" ON historical_navs
        USING (auth.role() = 'service_role')
        WITH CHECK (auth.role() = 'service_role');
    """
    
    print(sql)
    print("="*70)
    
    print("\n📋 STEP 2: RUN THE HISTORICAL DATA PROCESSOR")
    print("After creating the table, run:")
    print("python historical_loader.py")
    
    print("\n📋 STEP 3: WHAT THE SCRIPT WILL DO")
    print("1. Find WBR1 and WBR2A emails from CAMS")
    print("2. Extract and decrypt ZIP attachments")
    print("3. Parse DBF files")
    print("4. SAFETY CHECK: Show first record structure")
    print("5. Process WBR2A (Historical Transactions)")
    print("6. Process WBR1 (Historical NAVs)")
    print("7. Batch upsert to Supabase with progress reporting")
    
    print("\n🔍 SAFETY CHECKS BUILT IN:")
    print("✅ Script will print first DBF record structure")
    print("✅ Will stop if expected fields are missing")
    print("✅ Will ask for clarification on field mapping")
    print("✅ Progress reporting for batch operations")
    
    print("\n📊 EXPECTED OUTPUT:")
    print("🔍 SAFETY CHECK - WBR2A First Record Structure:")
    print("  FOLIO_NO: 123456789")
    print("  TRXN_DATE: 20240115")
    print("  AMOUNT: 5000.00")
    print("  ...")
    
    print("\n🔍 SAFETY CHECK - WBR1 First Record Structure:")
    print("  SCHEME_CODE: INF123")
    print("  ISIN: INF1234567890")
    print("  NAV_DATE: 20240115")
    print("  NAV: 15.2345")
    print("  ...")
    
    print("\n✅ WBR2A Batch 1/5: Upserted 500 transactions")
    print("✅ WBR1 Batch 1/15: Upserted 1000/15000 NAV records")
    
    print("\n🎯 READY TO PROCEED:")
    print("1. Create the table in Supabase SQL Editor")
    print("2. Run: python historical_loader.py")
    print("3. Script will handle the rest with safety checks!")

if __name__ == "__main__":
    print_setup_instructions()

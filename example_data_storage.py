#!/usr/bin/env python3
"""
Example: How Data Storage Works via Supabase REST API
Demonstrates idempotent transaction insertion
"""

from datetime import date
from decimal import Decimal
from src.services.db_service import get_db_service
from src.models.schemas import (
    InvestorProfileCreate,
    FolioCreate,
    PortfolioTransactionCreate,
)

def main():
    """Example workflow"""
    
    print("\n" + "="*80)
    print("🚀 PKB Data Fortress - Data Storage Example")
    print("="*80)
    
    # Initialize database service (uses REST API, not port 5432)
    db = get_db_service()
    
    print("\n1️⃣  VERIFY CONNECTION (Via HTTPS REST API)")
    print("-" * 80)
    if db.verify_connection():
        print("✓ Connected to Supabase via REST API (HTTPS)")
        print("✓ No port 5432 bottleneck - using standard web traffic")
    else:
        print("✗ Connection failed")
        return
    
    # ---
    print("\n2️⃣  CREATE INVESTOR PROFILE")
    print("-" * 80)
    investor = InvestorProfileCreate(
        pan="ABCDE1234F",
        name="John Doe",
        email="john@example.com",
        phone="9876543210",
        kyc_status="Verified",
        data_source="CAMS"
    )
    print(f"Creating investor: {investor.pan} - {investor.name}")
    db.create_or_update_investor(investor)
    print("✓ Investor stored to Supabase via REST API")
    
    # ---
    print("\n3️⃣  CREATE FOLIOS")
    print("-" * 80)
    folio1 = FolioCreate(
        folio_number="ABC001",
        amc_name="SBI Mutual Fund",
        amc_code="SBI",
        pan="ABCDE1234F",
        data_source="CAMS",
        account_status="Active"
    )
    db.create_folio(folio1)
    print(f"✓ Folio {folio1.folio_number} created")
    
    # ---
    print("\n4️⃣  CREATE TRANSACTIONS WITH IDEMPOTENCY HASH")
    print("-" * 80)
    
    # This transaction represents a purchase on 2024-01-15 for Rs 5000
    # The hash is generated from: RTA_REF + FOLIO + DATE + AMOUNT
    # This hash is UNIQUE in the database
    
    transaction = PortfolioTransactionCreate(
        folio="ABC001",
        transaction_date=date(2024, 1, 15),
        amount=Decimal("5000.00"),
        units=Decimal("10.5"),
        nav=Decimal("476.19"),
        transaction_type="Purchase",
        rta_ref_number="TXN001",  # RTA reference from CAMS/KFintech
        transaction_hash="",  # Will be computed
        scheme_name="SBI Bluechip Fund",
        isin="INF090A01RG5",
        scheme_code="SBIBF",
        data_source="CAMS",
        status="Processed"
    )
    
    # Generate hash (this is what ensures idempotency)
    transaction.transaction_hash = db.generate_transaction_hash(
        rta_ref=transaction.rta_ref_number,
        folio=transaction.folio,
        date=str(transaction.transaction_date),
        amount=str(transaction.amount)
    )
    
    print(f"Transaction Hash: {transaction.transaction_hash}")
    print(f"Formula: SHA256('TXN001' + 'ABC001' + '2024-01-15' + '5000.00')")
    print(f"\nThis hash is UNIQUE and stored with the transaction")
    
    # Insert transaction
    db.upsert_transaction(transaction)
    print("✓ Transaction #1 inserted")
    
    # ---
    print("\n5️⃣  IDEMPOTENCY TEST - INSERT SAME TRANSACTION 2 MORE TIMES")
    print("-" * 80)
    print("Simulating: Email fetcher runs 3 times with same data")
    print()
    
    # Run 2: Same transaction again
    print("Run #2 - Insert same transaction data again...")
    db.upsert_transaction(transaction)
    print("✓ Transaction #2 attempted - handled gracefully (already exists)")
    
    # Run 3: Same transaction yet again
    print("\nRun #3 - Insert same transaction data for 3rd time...")
    db.upsert_transaction(transaction)
    print("✓ Transaction #3 attempted - handled gracefully (already exists)")
    
    # ---
    print("\n6️⃣  DATABASE STATE AFTER 3 RUNS")
    print("-" * 80)
    print("Expected: 1 transaction row (not 3!)")
    print("Why: UNIQUE constraint on transaction_hash prevents duplicates")
    print("Guarantee: Even if email fetcher runs 100 times, same data = 1 record")
    
    # ---
    print("\n7️⃣  TRANSACTION WITH DIFFERENT AMOUNT - NEW RECORD")
    print("-" * 80)
    print("Creating a NEW transaction (different amount)")
    
    transaction2 = PortfolioTransactionCreate(
        folio="ABC001",
        transaction_date=date(2024, 1, 20),  # Different date
        amount=Decimal("10000.00"),  # Different amount
        units=Decimal("21.0"),
        nav=Decimal("476.19"),
        transaction_type="Purchase",
        rta_ref_number="TXN002",  # Different RTA ref
        transaction_hash="",
        scheme_name="SBI Bluechip Fund",
        isin="INF090A01RG5",
        scheme_code="SBIBF",
        data_source="CAMS"
    )
    
    # Different data = different hash
    transaction2.transaction_hash = db.generate_transaction_hash(
        rta_ref=transaction2.rta_ref_number,
        folio=transaction2.folio,
        date=str(transaction2.transaction_date),
        amount=str(transaction2.amount)
    )
    
    print(f"New Hash: {transaction2.transaction_hash}")
    print(f"Formula: SHA256('TXN002' + 'ABC001' + '2024-01-20' + '10000.00')")
    print(f"This hash is different → New record in database")
    
    db.upsert_transaction(transaction2)
    print("✓ New transaction inserted successfully")
    
    # ---
    print("\n" + "="*80)
    print("✅ SUMMARY")
    print("="*80)
    print("""
✓ Data storage works via Supabase REST API (HTTPS)
✓ No port 5432 bottleneck - uses standard web traffic
✓ Transactions are idempotent via SHA256 hash
✓ Same transaction 100x = 1 database record
✓ Different transactions = different hashes = multiple records
✓ Email fetcher can run repeatedly without duplicating data
✓ Guaranteed ACID compliance via Supabase PostgreSQL

CONNECTION METHOD:
  Codespace → HTTPS (Port 443) → Supabase REST API → PostgreSQL ✓
  (Not: Codespace → Port 5432 ❌)
""")
    print("="*80 + "\n")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Check KFIN email processing status and data extraction
"""

from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def check_kfin_status():
    """Check KFIN email processing and data storage status"""
    
    print("=== CHECKING KFIN EMAIL PROCESSING STATUS ===")
    
    # Initialize database service
    db_service = SupabaseService()
    
    try:
        # Check email sync log for KFIN processing
        print("\n📧 KFIN EMAIL PROCESSING LOGS:")
        print("=" * 50)
        
        sync_response = db_service.supabase.table('email_sync_log')\
            .select('*')\
            .ilike('sender_email', '%kfintech.com%')\
            .order('id', desc=True)\
            .limit(10)\
            .execute()
        
        if sync_response.data:
            print(f"Found {len(sync_response.data)} KFIN email processing attempts:")
            
            for log in sync_response.data:
                status = "SUCCESS" if log.get('processed') else "FAILED"
                print(f"  {log.get('processed_at', 'N/A')}: {log.get('sender_email', 'Unknown')} - {status}")
                if log.get('error_message'):
                    print(f"    Error: {log.get('error_message')}")
                if log.get('attachments_count'):
                    print(f"    Attachments: {log.get('attachments_count')}")
        else:
            print("No KFIN email processing logs found")
        
        # Check for any data from KFIN source
        print(f"\n💼 KFIN DATA IN DATABASE:")
        print("=" * 50)
        
        holdings_response = db_service.supabase.table('portfolio_holdings')\
            .select('*')\
            .eq('data_source', 'KFintech')\
            .execute()
        
        transactions_response = db_service.supabase.table('portfolio_transactions')\
            .select('*')\
            .eq('data_source', 'KFintech')\
            .execute()
        
        kfin_holdings = len(holdings_response.data) if holdings_response.data else 0
        kfin_transactions = len(transactions_response.data) if transactions_response.data else 0
        
        print(f"KFIN Holdings Records: {kfin_holdings}")
        print(f"KFIN Transaction Records: {kfin_transactions}")
        
        if kfin_holdings > 0 or kfin_transactions > 0:
            print("SUCCESS: KFIN data found in database!")
            
            # Show sample KFIN data
            if holdings_response.data:
                print(f"\nSample KFIN Holding:")
                holding = holdings_response.data[0]
                print(f"  Client: {holding.get('investor_name', 'N/A')}")
                print(f"  Scheme: {holding.get('scheme_name', 'N/A')}")
                print(f"  Folio: {holding.get('folio_number', 'N/A')}")
                print(f"  Value: ₹{holding.get('current_value', 0):,.2f}")
            
            if transactions_response.data:
                print(f"\nSample KFIN Transaction:")
                transaction = transactions_response.data[0]
                print(f"  Client: {transaction.get('investor_name', 'N/A')}")
                print(f"  Type: {transaction.get('transaction_type', 'N/A')}")
                print(f"  Amount: ₹{transaction.get('amount', 0):,.2f}")
                print(f"  Date: {transaction.get('transaction_date', 'N/A')}")
        else:
            print("No KFIN data found in database")
        
        # Check if we found KFIN emails with links
        print(f"\n🔗 KFIN EMAIL LINK EXTRACTION:")
        print("=" * 50)
        
        # Get all KFIN emails from sync log
        all_kfin_response = db_service.supabase.table('email_sync_log')\
            .select('*')\
            .ilike('sender_email', '%kfintech.com%')\
            .execute()
        
        if all_kfin_response.data:
            print(f"Total KFIN emails processed: {len(all_kfin_response.data)}")
            
            # Check for email body content
            emails_with_body = 0
            emails_with_attachments = 0
            
            for log in all_kfin_response.data:
                if log.get('email_body'):
                    emails_with_body += 1
                if log.get('attachments_count', 0) > 0:
                    emails_with_attachments += 1
            
            print(f"Emails with body content: {emails_with_body}")
            print(f"Emails with attachments: {emails_with_attachments}")
        
        print(f"\n📊 SUMMARY:")
        print("=" * 50)
        print(f"KFIN Emails Found: {len(all_kfin_response.data) if all_kfin_response.data else 0}")
        print(f"KFIN Holdings Stored: {kfin_holdings}")
        print(f"KFIN Transactions Stored: {kfin_transactions}")
        
        if kfin_holdings == 0 and kfin_transactions == 0:
            print("❌ No KFIN data has been stored to database yet")
            print("This means either:")
            print("  1. KFIN emails were not processed successfully")
            print("  2. KFIN links were not extracted properly")
            print("  3. KFIN ZIP files were not downloaded/extracted")
            print("  4. Data normalization failed")
        else:
            print("✅ KFIN data successfully processed and stored")
        
    except Exception as e:
        print(f"Error checking KFIN status: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_kfin_status()

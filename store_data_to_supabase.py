#!/usr/bin/env python3
"""
Clear sync log and store CAMS data to Supabase
"""

from src.services.email_fetcher import get_email_fetcher
from src.services.file_processor import get_file_processor
from src.services.data_normalizer import get_data_normalizer
from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def store_data_to_supabase():
    """Clear sync log and store CAMS data to Supabase"""
    
    print("=== STORING DATA TO SUPABASE ===")
    
    # Clear email sync log
    db_service = SupabaseService()
    try:
        result = db_service.supabase.table('email_sync_log').delete().execute()
        print(f"Cleared {len(result.data) if result.data else 0} email sync log entries")
    except Exception as e:
        print(f"Error clearing sync log: {e}")
    
    # Initialize services
    fetcher = get_email_fetcher(db_service=db_service)
    processor = get_file_processor()
    normalizer = get_data_normalizer()

    if not fetcher.connect():
        print("Email connection failed")
        return
    
    print("\n📧 FETCHING AND PROCESSING CAMS EMAILS...")
    
    # Get CAMS emails
    cams_data = fetcher.fetch_cams_emails(days_back=7)
    print(f"Found {len(cams_data)} CAMS emails to process")
    
    total_holdings = []
    total_transactions = []
    
    if cams_data:
        for i, email in enumerate(cams_data[:3]):  # Process first 3 emails
            print(f"\n--- Processing CAMS Email {i+1} ---")
            print(f"Subject: {email['subject']}")
            
            # Process attachments
            for j, attachment in enumerate(email['attachments']):
                print(f"  Attachment {j+1}: {attachment['filename']}")
                
                result = processor.process_zip_file(
                    zip_content=attachment['content'],
                    password=None,  # Should use preset password
                    data_source="CAMS"
                )
                
                if result['metadata']['success']:
                    print(f"  SUCCESS! Extracted {len(result['holdings'])} holdings and {len(result['transactions'])} transactions")
                    
                    # Add to totals
                    total_holdings.extend(result['holdings'])
                    total_transactions.extend(result['transactions'])
                    
                    # Show sample data
                    if result['holdings']:
                        holding = result['holdings'][0]
                        print(f"    Sample client: {holding.get('FOLIOCHK', 'N/A')}")
                        print(f"    Sample name: {holding.get('INV_NAME', 'N/A')}")
                    
                    if result['transactions']:
                        transaction = result['transactions'][0]
                        print(f"    Sample client: {transaction.get('FOLIOCHK', 'N/A')}")
                        print(f"    Sample name: {transaction.get('INV_NAME', 'N/A')}")
                else:
                    print(f"  Failed: {result['metadata']['error']}")
    
    print(f"\n📊 TOTAL DATA EXTRACTED:")
    print(f"Holdings: {len(total_holdings)}")
    print(f"Transactions: {len(total_transactions)}")
    
    if total_holdings or total_transactions:
        print(f"\n🔄 NORMALIZING DATA...")
        
        # Normalize data
        normalized_holdings = normalizer.normalize_holdings_batch(total_holdings)
        normalized_transactions = normalizer.normalize_transactions_batch(total_transactions)
        
        print(f"Normalized holdings: {len(normalized_holdings)}")
        print(f"Normalized transactions: {len(normalized_transactions)}")
        
        print(f"\n💾 STORING TO SUPABASE...")
        
        try:
            # Store portfolio data
            portfolio_data = {
                'holdings': normalized_holdings,
                'transactions': normalized_transactions
            }
            
            stored_holdings = db_service.store_portfolio_data(portfolio_data)
            print(f"✅ Successfully stored {len(stored_holdings)} holdings to Supabase")
            
            # Store transactions if any
            if normalized_transactions:
                stored_transactions = db_service.store_portfolio_data(portfolio_data)
                print(f"✅ Successfully stored {len(normalized_transactions)} transactions to Supabase")
            
            print(f"\n🎉 DATA STORAGE COMPLETE!")
            print(f"All CAMS data has been successfully stored to Supabase database")
            
        except Exception as e:
            print(f"❌ Error storing data: {e}")
            import traceback
            traceback.print_exc()
    else:
        print(f"\n❌ NO DATA TO STORE")
        print(f"No holdings or transactions were extracted from CAMS emails")
    
    fetcher.disconnect()
    
    # Generate client-wise report
    print(f"\n📋 GENERATING CLIENT-WISE REPORT...")
    generate_client_report(db_service)

def generate_client_report(db_service):
    """Generate client-wise mutual funds report from Supabase"""
    
    try:
        # Query holdings data
        holdings_response = db_service.supabase.table('portfolio_holdings')\
            .select('*')\
            .order('id', desc=True)\
            .limit(100)\
            .execute()
        
        # Query transactions data
        transactions_response = db_service.supabase.table('portfolio_transactions')\
            .select('*')\
            .order('id', desc=True)\
            .limit(100)\
            .execute()
        
        if holdings_response.data or transactions_response.data:
            print(f"\n📊 CLIENT-WISE MUTUAL FUNDS REPORT")
            print(f"=" * 60)
            
            # Group by client
            clients = {}
            
            # Process holdings
            for holding in holdings_response.data:
                client_name = holding.get('investor_name', 'Unknown Client')
                if client_name not in clients:
                    clients[client_name] = {
                        'total_holdings': 0,
                        'total_value': 0.0,
                        'schemes': set(),
                        'folios': set()
                    }
                
                clients[client_name]['total_holdings'] += 1
                clients[client_name]['schemes'].add(holding.get('scheme_name', 'Unknown'))
                clients[client_name]['folios'].add(holding.get('folio_number', 'Unknown'))
                
                try:
                    value = float(holding.get('current_value', 0))
                    clients[client_name]['total_value'] += value
                except (ValueError, TypeError):
                    pass
            
            # Process transactions
            for transaction in transactions_response.data:
                client_name = transaction.get('investor_name', 'Unknown Client')
                if client_name not in clients:
                    clients[client_name] = {
                        'total_holdings': 0,
                        'total_value': 0.0,
                        'schemes': set(),
                        'folios': set()
                    }
            
            # Display client-wise summary
            print(f"\n👥 CLIENT SUMMARY:")
            for client_name, data in sorted(clients.items()):
                print(f"\n📋 Client: {client_name}")
                print(f"   Total Holdings: {data['total_holdings']}")
                print(f"   Total Value: ₹{data['total_value']:,.2f}")
                print(f"   Number of Schemes: {len(data['schemes'])}")
                print(f"   Number of Folios: {len(data['folios'])}")
                
                # Show schemes
                if data['schemes']:
                    schemes_list = sorted(list(data['schemes']))
                    print(f"   Schemes: {', '.join(schemes_list[:3])}")
                    if len(schemes_list) > 3:
                        print(f"   ... and {len(schemes_list) - 3} more schemes")
            
            print(f"\n📈 REPORT SUMMARY:")
            print(f"Total Clients: {len(clients)}")
            print(f"Total Holdings: {sum(data['total_holdings'] for data in clients.values())}")
            print(f"Total Portfolio Value: ₹{sum(data['total_value'] for data in clients.values()):,.2f}")
            
        else:
            print(f"\n❌ NO DATA FOUND IN SUPABASE")
            print(f"No holdings or transactions found in the database")
    
    except Exception as e:
        print(f"Error generating report: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    store_data_to_supabase()

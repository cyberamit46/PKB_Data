#!/usr/bin/env python3
"""
Query Supabase to show client-wise investment data and current values
"""

from src.services.db_service import SupabaseService
import logging

logging.basicConfig(level=logging.INFO)

def query_client_data():
    """Query and display client-wise investment data from Supabase"""
    
    print("=== QUERYING SUPABASE DATABASE ===")
    
    # Initialize database service
    db_service = SupabaseService()
    
    try:
        # Query portfolio holdings data
        print("\n📊 QUERYING HOLDINGS DATA...")
        holdings_response = db_service.supabase.table('portfolio_holdings')\
            .select('*')\
            .order('id', desc=True)\
            .limit(50)\
            .execute()
        
        clients = {}
        if holdings_response.data:
            print(f"Found {len(holdings_response.data)} holdings records")
            
            # Group by client/investor
            for holding in holdings_response.data:
                client_name = holding.get('investor_name', 'Unknown Client')
                
                if client_name not in clients:
                    clients[client_name] = {
                        'total_holdings': 0,
                        'total_value': 0.0,
                        'schemes': set(),
                        'latest_date': None
                    }
                
                clients[client_name]['total_holdings'] += 1
                clients[client_name]['schemes'].add(holding.get('scheme_name', 'Unknown Scheme'))
                
                # Calculate current value if available
                try:
                    current_value = float(holding.get('current_value', 0))
                    clients[client_name]['total_value'] += current_value
                except (ValueError, TypeError):
                    pass
                
                # Track latest date
                holding_date = holding.get('created_at')
                if holding_date:
                    if clients[client_name]['latest_date'] is None or holding_date > clients[client_name]['latest_date']:
                        clients[client_name]['latest_date'] = holding_date
            
            # Display client-wise summary
            print(f"\n👥 CLIENT-WISE HOLDINGS SUMMARY:")
            print("=" * 60)
            
            for client_name, data in sorted(clients.items()):
                print(f"\n📋 Client: {client_name}")
                print(f"   Total Holdings: {data['total_holdings']}")
                print(f"   Total Value: ₹{data['total_value']:,.2f}")
                print(f"   Number of Schemes: {len(data['schemes'])}")
                print(f"   Latest Entry: {data['latest_date']}")
                
                # Show unique schemes
                if data['schemes']:
                    schemes_list = sorted(list(data['schemes']))
                    print(f"   Schemes: {', '.join(schemes_list[:5])}")
                    if len(schemes_list) > 5:
                        print(f"   ... and {len(schemes_list) - 5} more schemes")
            
            # Show detailed holdings for first few clients
            print(f"\n📄 DETAILED HOLDINGS (First 3 clients):")
            print("=" * 60)
            
            client_count = 0
            for client_name, data in sorted(clients.items()):
                if client_count >= 3:
                    break
                
                print(f"\n🔍 Detailed holdings for {client_name}:")
                
                # Get detailed holdings for this client
                client_holdings = db_service.supabase.table('portfolio_holdings')\
                    .select('*')\
                    .eq('investor_name', client_name)\
                    .order('id', desc=True)\
                    .limit(5)\
                    .execute()
                
                if client_holdings.data:
                    for i, holding in enumerate(client_holdings.data, 1):
                        print(f"   {i}. {holding.get('scheme_name', 'Unknown Scheme')}")
                        print(f"      Folio: {holding.get('folio_number', 'N/A')}")
                        print(f"      Units: {holding.get('units', 'N/A')}")
                        print(f"      Value: ₹{holding.get('current_value', 0):,.2f}")
                        print(f"      Date: {holding.get('created_at', 'N/A')}")
                        print()
                
                client_count += 1
        
        else:
            print("No holdings data found in database")
        
        # Query transactions data
        print(f"\n💳 QUERYING TRANSACTIONS DATA...")
        transactions_response = db_service.supabase.table('portfolio_transactions')\
            .select('*')\
            .order('id', desc=True)\
            .limit(50)\
            .execute()
        
        transaction_clients = {}
        if transactions_response.data:
            print(f"Found {len(transactions_response.data)} transaction records")
            
            # Group transactions by client
            for transaction in transactions_response.data:
                client_name = transaction.get('investor_name', 'Unknown Client')
                
                if client_name not in transaction_clients:
                    transaction_clients[client_name] = {
                        'total_transactions': 0,
                        'total_amount': 0.0,
                        'transaction_types': set(),
                        'latest_date': None
                    }
                
                transaction_clients[client_name]['total_transactions'] += 1
                transaction_clients[client_name]['transaction_types'].add(transaction.get('transaction_type', 'Unknown'))
                
                # Calculate transaction amount
                try:
                    amount = float(transaction.get('amount', 0))
                    transaction_clients[client_name]['total_amount'] += amount
                except (ValueError, TypeError):
                    pass
                
                # Track latest date
                trans_date = transaction.get('transaction_date')
                if trans_date:
                    if transaction_clients[client_name]['latest_date'] is None or trans_date > transaction_clients[client_name]['latest_date']:
                        transaction_clients[client_name]['latest_date'] = trans_date
            
            # Display client-wise transaction summary
            print(f"\n💰 CLIENT-WISE TRANSACTIONS SUMMARY:")
            print("=" * 60)
            
            for client_name, data in sorted(transaction_clients.items()):
                print(f"\n📋 Client: {client_name}")
                print(f"   Total Transactions: {data['total_transactions']}")
                print(f"   Total Amount: ₹{data['total_amount']:,.2f}")
                print(f"   Transaction Types: {', '.join(sorted(list(data['transaction_types'])))}")
                print(f"   Latest Transaction: {data['latest_date']}")
            
            # Show recent transactions for first few clients
            print(f"\n📄 RECENT TRANSACTIONS (First 3 clients):")
            print("=" * 60)
            
            trans_client_count = 0
            for client_name, data in sorted(transaction_clients.items()):
                if trans_client_count >= 3:
                    break
                
                print(f"\n🔍 Recent transactions for {client_name}:")
                
                # Get detailed transactions for this client
                client_transactions = db_service.supabase.table('portfolio_transactions')\
                    .select('*')\
                    .eq('investor_name', client_name)\
                    .order('id', desc=True)\
                    .limit(5)\
                    .execute()
                
                if client_transactions.data:
                    for i, transaction in enumerate(client_transactions.data, 1):
                        print(f"   {i}. {transaction.get('transaction_type', 'Unknown')} - ₹{transaction.get('amount', 0):,.2f}")
                        print(f"      Scheme: {transaction.get('scheme_name', 'N/A')}")
                        print(f"      Date: {transaction.get('transaction_date', 'N/A')}")
                        print(f"      Units: {transaction.get('units', 'N/A')}")
                        print()
                
                trans_client_count += 1
        
        else:
            print("No transaction data found in database")
        
        # Query email sync log to show processing status
        print(f"\n📧 EMAIL PROCESSING STATUS:")
        print("=" * 60)
        
        sync_response = db_service.supabase.table('email_sync_log')\
            .select('*')\
            .order('id', desc=True)\
            .limit(20)\
            .execute()
        
        if sync_response.data:
            print(f"Last {len(sync_response.data)} email processing attempts:")
            
            processed_count = 0
            error_count = 0
            
            for log_entry in sync_response.data:
                status = "✅ Success" if log_entry.get('processed') else "❌ Failed"
                print(f"   {log_entry.get('processed_at', 'N/A')}: {log_entry.get('sender_email', 'Unknown')} - {status}")
                
                if log_entry.get('processed'):
                    processed_count += 1
                else:
                    error_count += 1
                    if log_entry.get('error_message'):
                        print(f"      Error: {log_entry.get('error_message')}")
            
            print(f"\n📊 Processing Summary:")
            print(f"   Successfully Processed: {processed_count}")
            print(f"   Failed: {error_count}")
            if processed_count + error_count > 0:
                print(f"   Success Rate: {(processed_count/(processed_count+error_count))*100:.1f}%")
        
        else:
            print("No email processing logs found")
        
        # Database summary
        print(f"\n🎯 DATABASE SUMMARY:")
        print("=" * 60)
        print(f"Total Clients with Holdings: {len(clients)}")
        print(f"Total Clients with Transactions: {len(transaction_clients)}")
        print(f"Total Holdings Records: {len(holdings_response.data) if holdings_response.data else 0}")
        print(f"Total Transaction Records: {len(transactions_response.data) if transactions_response.data else 0}")
        
    except Exception as e:
        print(f"Error querying database: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    query_client_data()

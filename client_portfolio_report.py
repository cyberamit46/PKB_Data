#!/usr/bin/env python3
"""
Client Portfolio Report - Query Supabase Data Fortress
Generates human-readable, client-wise portfolio summary
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from typing import List, Dict, Any
from collections import defaultdict

# Core dependencies
try:
    from supabase import create_client
    from tabulate import tabulate
except ImportError as e:
    print(f"❌ Missing dependency: {e}")
    print("Please install: pip install supabase tabulate python-dotenv")
    sys.exit(1)

class ClientPortfolioReport:
    """Generate client-wise portfolio reports from Supabase Data Fortress"""
    
    def __init__(self):
        """Initialize Supabase connection"""
        # Load environment
        env_path = Path(__file__).parent / "Resources" / ".env"
        load_dotenv(dotenv_path=env_path)
        
        # Initialize Supabase
        self.supabase_url = os.getenv('SUPABASE_URL')
        self.supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
        self.supabase = create_client(self.supabase_url, self.supabase_service_key)
        
        print("✅ Connected to Supabase Data Fortress")
    
    def fetch_folios(self) -> List[Dict[str, Any]]:
        """Fetch all folios"""
        try:
            response = self.supabase.table('folios').select('*').execute()
            return response.data if response.data else []
        except Exception as e:
            print(f"❌ Error fetching folios: {e}")
            return []
    
    def fetch_portfolio_transactions(self) -> List[Dict[str, Any]]:
        """Fetch all portfolio transactions"""
        try:
            response = self.supabase.table('portfolio_transactions').select('*').execute()
            return response.data if response.data else []
        except Exception as e:
            print(f"❌ Error fetching portfolio transactions: {e}")
            return []
    
    def generate_portfolio_report(self) -> List[Dict[str, Any]]:
        """Generate portfolio report with available data"""
        print("🔍 Fetching data from Supabase Data Fortress...")
        
        # Fetch all data
        folios = self.fetch_folios()
        transactions = self.fetch_portfolio_transactions()
        
        print(f"📊 Found {len(folios)} folios, {len(transactions)} transactions")
        
        # Group transactions by scheme code (transaction_desc represents scheme)
        portfolio_data = defaultdict(lambda: {'amount': 0.0, 'units': 0.0, 'transaction_count': 0})
        
        for transaction in transactions:
            scheme_code = transaction.get('transaction_desc', 'Unknown')
            amount = float(transaction.get('amount', 0))
            units = float(transaction.get('units', 0))
            transaction_date = transaction.get('transaction_date', 'Unknown')
            
            # Aggregate the data by scheme
            portfolio_data[scheme_code]['amount'] += amount
            portfolio_data[scheme_code]['units'] += units
            portfolio_data[scheme_code]['transaction_count'] += 1
            portfolio_data[scheme_code]['scheme_code'] = scheme_code
            
            # Track date range
            if 'first_date' not in portfolio_data[scheme_code]:
                portfolio_data[scheme_code]['first_date'] = transaction_date
                portfolio_data[scheme_code]['last_date'] = transaction_date
            else:
                if transaction_date < portfolio_data[scheme_code]['first_date']:
                    portfolio_data[scheme_code]['first_date'] = transaction_date
                if transaction_date > portfolio_data[scheme_code]['last_date']:
                    portfolio_data[scheme_code]['last_date'] = transaction_date
        
        # Convert to list for display
        report_data = []
        for scheme_code, data in portfolio_data.items():
            report_data.append({
                'investor_name': 'Portfolio Summary',  # Generic since we don't have investor names
                'folio_number': f"{data['transaction_count']} transactions",
                'scheme_code': data['scheme_code'],
                'total_amount': data['amount'],
                'total_units': data['units'],
                'date_range': f"{data['first_date']} to {data['last_date']}"
            })
        
        return report_data
    
    def display_report(self, report_data: List[Dict[str, Any]]):
        """Display portfolio report in human-readable format"""
        if not report_data:
            print("📭 No portfolio data found")
            return
        
        print("\n📊 CLIENT PORTFOLIO REPORT")
        print("=" * 100)
        
        # Prepare data for tabulate
        headers = ['Investor Name', 'Scheme Code', 'Total Amount Invested', 'Total Units', 'Transactions', 'Date Range']
        table_data = []
        
        for row in report_data:
            table_data.append([
                row['investor_name'],
                row['scheme_code'],
                f"₹{row['total_amount']:,.2f}",
                f"{row['total_units']:,.3f}",
                row['folio_number'],  # This now contains transaction count
                row.get('date_range', 'N/A')
            ])
        
        # Display table
        print(tabulate(table_data, headers=headers, tablefmt='grid'))
        
        # Summary
        total_schemes = len(set(row['scheme_code'] for row in report_data))
        total_amount = sum(row['total_amount'] for row in report_data)
        total_units = sum(row['total_units'] for row in report_data)
        total_transactions = sum(int(row['folio_number'].split()[0]) for row in report_data)
        
        print(f"\n📈 SUMMARY")
        print("=" * 40)
        print(f"Total Schemes: {total_schemes}")
        print(f"Total Amount Invested: ₹{total_amount:,.2f}")
        print(f"Total Units: {total_units:,.3f}")
        print(f"Total Transactions: {total_transactions}")
        
        # Additional insights
        print(f"\n💡 INSIGHTS")
        print("=" * 40)
        if total_amount > 0:
            avg_transaction = total_amount / total_transactions
            print(f"Average Transaction Size: ₹{avg_transaction:,.2f}")
        
        if len(report_data) == 1:
            scheme = report_data[0]['scheme_code']
            print(f"Single Scheme Portfolio: {scheme}")
        else:
            print(f"Diversified Portfolio: {total_schemes} schemes")
    
    def run(self):
        """Run the complete portfolio report generation"""
        print("🚀 CLIENT PORTFOLIO REPORT GENERATOR")
        print("=" * 50)
        
        try:
            # Generate report
            report_data = self.generate_portfolio_report()
            
            # Display results
            self.display_report(report_data)
            
            print("\n✅ Portfolio report completed successfully!")
            
        except Exception as e:
            print(f"❌ Error generating portfolio report: {e}")
            import traceback
            traceback.print_exc()

def main():
    """Main execution function"""
    try:
        reporter = ClientPortfolioReport()
        reporter.run()
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

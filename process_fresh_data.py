#!/usr/bin/env python3
"""
Process Fresh 7-Day Data - Use RTA Parser to process new files
Monitors idempotency shield and processes files from input folder
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Core dependencies
try:
    from rta_parser import RTAParser
except ImportError as e:
    print(f"❌ Missing dependency: {e}")
    print("Please install: pip install python-dotenv")
    sys.exit(1)

class FreshDataProcessor:
    """Process fresh 7-day data with idempotency monitoring"""
    
    def __init__(self):
        """Initialize the processor"""
        # Load environment
        env_path = Path(__file__).parent / "Resources" / ".env"
        load_dotenv(dotenv_path=env_path)
        
        # Initialize RTA Parser
        self.parser = RTAParser()
        self.input_folder = Path(__file__).parent / "input"
        
        print("✅ Fresh Data Processor initialized")
        print(f"📁 Input folder: {self.input_folder}")
    
    def find_zip_files(self) -> list[Path]:
        """Find all ZIP files in the input folder"""
        zip_files = list(self.input_folder.glob("*.zip"))
        print(f"📦 Found {len(zip_files)} ZIP files in input folder")
        
        for zip_file in zip_files:
            print(f"  📄 {zip_file.name}")
        
        return zip_files
    
    def process_zip_file(self, zip_path: Path) -> dict:
        """Process a single ZIP file with detailed logging"""
        print(f"\n🔄 Processing ZIP file: {zip_path.name}")
        print("=" * 60)
        
        try:
            # Process the ZIP file using RTA Parser
            results = self.parser.process_zip_file(zip_path)
            
            # Display results
            print(f"\n📊 Processing Results for {zip_path.name}:")
            print(f"  Investor Profiles: {results.get('investor_profiles', 0)} records")
            print(f"  Folios: {results.get('folios', 0)} records")
            print(f"  Portfolio Transactions: {results.get('portfolio_transactions', 0)} records")
            
            # Calculate total
            total_records = sum(results.values())
            print(f"  Total Records: {total_records}")
            
            return results
            
        except Exception as e:
            print(f"❌ Error processing {zip_path.name}: {e}")
            return {}
    
    def run(self):
        """Run the fresh data processing"""
        print("🚀 FRESH 7-DAY DATA PROCESSOR")
        print("=" * 60)
        print("🎯 Objective: Process new files with idempotency monitoring")
        print("📋 Monitoring for 'Skipping existing transaction' vs 'Inserting new record'")
        print()
        
        # Find ZIP files
        zip_files = self.find_zip_files()
        
        if not zip_files:
            print("📭 No ZIP files found in input folder")
            print("💡 Please place fresh 7-day .zip files in the input folder")
            return
        
        # Process each ZIP file
        total_results = {
            'investor_profiles': 0,
            'folios': 0,
            'portfolio_transactions': 0
        }
        
        for zip_file in zip_files:
            results = self.process_zip_file(zip_file)
            
            # Accumulate results
            for table, count in results.items():
                total_results[table] += count
        
        # Final summary
        print(f"\n🎉 PROCESSING COMPLETE")
        print("=" * 60)
        print(f"📊 Total Results across all files:")
        print(f"  Investor Profiles: {total_results['investor_profiles']} records")
        print(f"  Folios: {total_results['folios']} records")
        print(f"  Portfolio Transactions: {total_results['portfolio_transactions']} records")
        print(f"  Total Records: {sum(total_results.values())}")
        
        print(f"\n💡 IDEMPOTENCY SHIELD STATUS:")
        print(f"  ✅ Old records should show 'Skipping existing transaction'")
        print(f"  ✅ New records should show 'Inserting new record'")
        print(f"  ✅ Check the logs above for verification")

def main():
    """Main execution function"""
    try:
        processor = FreshDataProcessor()
        processor.run()
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

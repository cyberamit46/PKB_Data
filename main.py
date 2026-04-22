#!/usr/bin/env python3
"""
Main Entry Point - PKB Data Fortress Module 1
Orchestrates the complete email fetching, parsing, and data storage pipeline
Includes APScheduler for automated daily runs
"""

import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
except ImportError:
    raise ImportError("Install APScheduler: pip install APScheduler")

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

import config
from src.services.email_fetcher import EmailFetcher, get_email_fetcher
from src.services.file_processor import FileProcessor, get_file_processor
from src.services.data_normalizer import DataNormalizer, get_data_normalizer
from src.services.db_service import SupabaseService
from src.models.schemas import EmailSyncLogCreate

# ============================================================================
# LOGGING SETUP
# ============================================================================

def setup_logging():
    """Configure logging to console and file"""
    
    # Create logger
    logger = logging.getLogger('pkb_fortress')
    logger.setLevel(logging.DEBUG if config.LOG_LEVEL == 'DEBUG' else logging.INFO)
    
    # Create formatters
    formatter = logging.Formatter(config.LOG_FORMAT)
    
    # Console handler
    if config.LOG_TO_CONSOLE:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    # File handler
    if config.LOG_TO_FILE:
        config.LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(config.LOG_FILE)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger


logger = setup_logging()


# ============================================================================
# PIPELINE ORCHESTRATION
# ============================================================================

class DataFortressOrchestrator:
    """
    Orchestrates the complete data processing pipeline:
    1. Email Fetcher → Download CAMS/KFintech emails with attachments
    2. File Processor → Extract ZIP files and parse DBF files
    3. Data Normalizer → Map fields and generate hashes
    4. Supabase Service → Insert idempotent records
    """
    
    def __init__(self):
        """Initialize orchestrator with all services"""
        self.db_service = SupabaseService()
        self.email_fetcher = None
        self.file_processor = None
        self.stats = {
            'emails_processed': 0,
            'holdings_imported': 0,
            'transactions_imported': 0,
            'errors': 0,
            'start_time': None,
            'end_time': None,
        }
    
    def initialize_email_fetcher(self) -> bool:
        """
        Initialize email fetcher with credentials
        
        Returns:
            True if successful connection, False otherwise
        """
        try:
            logger.info("📧 Initializing Email Fetcher...")
            
            if not config.IMAP_EMAIL or not config.IMAP_PASSWORD:
                logger.error("✗ IMAP credentials not configured in environment")
                return False
            
            self.email_fetcher = EmailFetcher(
                email_address=config.IMAP_EMAIL,
                app_password=config.IMAP_PASSWORD,
                imap_host=config.IMAP_HOST,
                imap_port=config.IMAP_PORT,
                db_service=self.db_service
            )
            
            # Connect to email server
            if not self.email_fetcher.connect():
                logger.error("✗ Failed to connect to email server")
                return False
            
            logger.info("✓ Email Fetcher initialized and connected")
            return True
        
        except Exception as e:
            logger.error(f"✗ Error initializing Email Fetcher: {e}")
            return False
    
    def initialize_file_processor(self) -> bool:
        """
        Initialize file processor
        
        Returns:
            True if successful
        """
        try:
            logger.info("📁 Initializing File Processor...")
            
            self.file_processor = FileProcessor(temp_dir=config.TEMP_DIR)
            
            logger.info("✓ File Processor initialized")
            return True
        except Exception as e:
            logger.error(f"✗ Error initializing File Processor: {e}")
            return False
    
    def fetch_and_process_emails(self) -> Dict[str, Any]:
        """
        Step 1: Fetch emails and process attachments
        
        Returns:
            Dictionary with fetched email data
        """
        logger.info("\n" + "="*80)
        logger.info("🚀 STEP 1: FETCH AND PROCESS EMAILS")
        logger.info("="*80)
        
        if not self.email_fetcher or not self.email_fetcher.is_connected:
            logger.error("✗ Email fetcher not initialized")
            return {'cams': [], 'kfintech': []}
        
        try:
            # Fetch all mailback emails
            emails = self.email_fetcher.fetch_all_mailback_emails(
                days_back=config.EMAIL_SEARCH_DAYS
            )
            
            total_emails = len(emails.get('cams', [])) + len(emails.get('kfintech', []))
            logger.info(f"✓ Total emails fetched: {total_emails}")
            
            return emails
        except Exception as e:
            logger.error(f"✗ Error fetching emails: {e}")
            self.stats['errors'] += 1
            return {'cams': [], 'kfintech': []}
    
    def process_data_source(self, source_name: str, emails: list) -> Dict[str, Any]:
        """
        Process all emails for a specific data source (CAMS or KFintech)
        
        Args:
            source_name: 'CAMS' or 'KFintech'
            emails: List of email objects with attachments
            
        Returns:
            Aggregated processing results
        """
        logger.info(f"\n📧 Processing {source_name} emails ({len(emails)} total)...")
        
        aggregated = {
            'holdings': [],
            'transactions': [],
            'investors': {},
            'folios': {},
            'errors': []
        }
        
        normalizer = DataNormalizer(data_source=source_name)
        
        for email_idx, email_data in enumerate(emails, 1):
            email_uid = email_data.get('email_uid')
            subject = email_data.get('subject', 'Unknown')
            attachments = email_data.get('attachments', [])
            received_date = email_data.get('received_date')
            
            logger.info(f"\n📨 [{email_idx}/{len(emails)}] Processing: {subject}")
            
            try:
                # Check if we need to extract PAN from email content
                # For now, assume PAN is in email subject or can be extracted
                
                # Process ZIP attachments
                file_results = self.file_processor.process_email_attachments(
                    attachments=attachments,
                    password="PAN",  # TODO: Extract actual PAN from email
                    data_source=source_name
                )
                
                # Normalize holdings
                normalized_holdings = normalizer.normalize_holdings_batch(
                    file_results.get('holdings', [])
                )
                aggregated['holdings'].extend(normalized_holdings)
                
                # Normalize transactions
                normalized_transactions = normalizer.normalize_transactions_batch(
                    file_results.get('transactions', [])
                )
                aggregated['transactions'].extend(normalized_transactions)
                
                # Log email as processed
                email_log = EmailSyncLogCreate(
                    email_uid=email_uid,
                    sender_email=email_data.get('sender_email'),
                    subject=subject,
                    received_date=received_date,
                    data_source=source_name,
                    status='Processed',
                    file_name=', '.join([a.get('filename') for a in attachments]),
                    file_size=sum([a.get('size', 0) for a in attachments]),
                )
                
                self.db_service.log_email_sync(email_log)
                self.stats['emails_processed'] += 1
                
            except Exception as e:
                logger.error(f"✗ Error processing email: {e}")
                self.stats['errors'] += 1
                aggregated['errors'].append({
                    'email': subject,
                    'error': str(e)
                })
        
        logger.info(f"✓ {source_name} processing complete: "
                   f"{len(aggregated['holdings'])} holdings, "
                   f"{len(aggregated['transactions'])} transactions")
        
        return aggregated
    
    def store_data_to_supabase(self, data: Dict[str, Any]) -> bool:
        """
        Step 2: Store normalized data to Supabase with idempotency
        
        Args:
            data: Dictionary with holdings and transactions
            
        Returns:
            True if successful
        """
        logger.info("\n" + "="*80)
        logger.info("🚀 STEP 2: STORE DATA TO SUPABASE")
        logger.info("="*80)
        
        try:
            # Insert transactions (critical for idempotency)
            logger.info(f"\n💾 Inserting {len(data['transactions'])} transactions with idempotency...")
            
            for idx, transaction in enumerate(data['transactions'], 1):
                try:
                    self.db_service.upsert_transaction(transaction)
                    self.stats['transactions_imported'] += 1
                    
                    if idx % 10 == 0:
                        logger.info(f"  Progress: {idx}/{len(data['transactions'])} transactions")
                except Exception as e:
                    logger.warning(f"⚠ Transaction {transaction.rta_ref_number} skipped: {e}")
                    self.stats['errors'] += 1
            
            # Insert holdings
            logger.info(f"\n💾 Inserting {len(data['holdings'])} holdings...")
            
            for idx, holding in enumerate(data['holdings'], 1):
                try:
                    self.db_service.create_holding(holding)
                    self.stats['holdings_imported'] += 1
                except Exception as e:
                    logger.warning(f"⚠ Holding skipped: {e}")
                    self.stats['errors'] += 1
            
            logger.info("✓ Data storage complete")
            return True
        
        except Exception as e:
            logger.error(f"✗ Error storing data: {e}")
            self.stats['errors'] += 1
            return False
    
    def run_complete_pipeline(self, test_mode: bool = False) -> bool:
        """
        Run the complete data fortress pipeline
        
        Steps:
        1. Initialize services
        2. Fetch emails from IMAP
        3. Process CAMS emails
        4. Process KFintech emails
        5. Store all data to Supabase
        
        Args:
            test_mode: If True, don't actually connect to email/Supabase
            
        Returns:
            True if pipeline completed successfully
        """
        self.stats['start_time'] = datetime.now()
        
        logger.info("\n" + "="*80)
        logger.info("🏰 PKB DATA FORTRESS - COMPLETE PIPELINE")
        logger.info(f"Start Time: {self.stats['start_time']}")
        logger.info("="*80)
        
        try:
            # Initialize services
            if not test_mode:
                if not self.initialize_email_fetcher():
                    logger.error("✗ Failed to initialize Email Fetcher")
                    return False
            
            if not self.initialize_file_processor():
                logger.error("✗ Failed to initialize File Processor")
                return False
            
            # Fetch emails
            if not test_mode:
                all_emails = self.fetch_and_process_emails()
            else:
                logger.info("ℹ TEST MODE: Skipping actual email fetch")
                all_emails = {'cams': [], 'kfintech': []}
            
            # Process each data source
            aggregated_data = {
                'holdings': [],
                'transactions': [],
                'errors': []
            }
            
            if config.ENABLE_EMAIL_FETCHER and not test_mode:
                # Process CAMS emails
                cams_data = self.process_data_source('CAMS', all_emails.get('cams', []))
                aggregated_data['holdings'].extend(cams_data['holdings'])
                aggregated_data['transactions'].extend(cams_data['transactions'])
                aggregated_data['errors'].extend(cams_data['errors'])
                
                # Process KFintech emails
                kfintech_data = self.process_data_source('KFintech', all_emails.get('kfintech', []))
                aggregated_data['holdings'].extend(kfintech_data['holdings'])
                aggregated_data['transactions'].extend(kfintech_data['transactions'])
                aggregated_data['errors'].extend(kfintech_data['errors'])
            
            # Store to Supabase
            if config.ENABLE_FILE_PROCESSING:
                self.store_data_to_supabase(aggregated_data)
            else:
                logger.info("ℹ File processing disabled - skipping Supabase store")
            
            # Final report
            self.stats['end_time'] = datetime.now()
            duration = (self.stats['end_time'] - self.stats['start_time']).total_seconds()
            
            logger.info("\n" + "="*80)
            logger.info("✅ PIPELINE COMPLETE")
            logger.info("="*80)
            logger.info(f"Duration: {duration:.2f} seconds")
            logger.info(f"Emails Processed: {self.stats['emails_processed']}")
            logger.info(f"Transactions Imported: {self.stats['transactions_imported']}")
            logger.info(f"Holdings Imported: {self.stats['holdings_imported']}")
            logger.info(f"Errors: {self.stats['errors']}")
            logger.info("="*80)
            
            return True
        
        except Exception as e:
            logger.error(f"✗ Pipeline error: {e}")
            self.stats['errors'] += 1
            return False
        
        finally:
            # Cleanup
            if self.email_fetcher and self.email_fetcher.is_connected:
                self.email_fetcher.disconnect()


# ============================================================================
# SCHEDULER
# ============================================================================

class DataFortressScheduler:
    """Background scheduler for automated pipeline runs"""
    
    def __init__(self):
        """Initialize scheduler"""
        self.scheduler = BackgroundScheduler()
        self.orchestrator = None
    
    def job_callback(self):
        """Scheduled job callback"""
        logger.info(f"\n⏰ Scheduled job triggered at {datetime.now()}")
        
        if self.orchestrator:
            self.orchestrator.run_complete_pipeline()
        else:
            logger.error("✗ Orchestrator not initialized")
    
    def start(self, orchestrator: DataFortressOrchestrator):
        """
        Start the scheduler
        
        Args:
            orchestrator: DataFortressOrchestrator instance
        """
        self.orchestrator = orchestrator
        
        try:
            # Add job with cron trigger (IST timezone)
            trigger = CronTrigger(
                hour=config.SCHEDULER_CONFIG['hour'],
                minute=config.SCHEDULER_CONFIG['minute'],
                timezone=config.SCHEDULER_CONFIG['timezone']
            )
            
            self.scheduler.add_job(
                self.job_callback,
                trigger=trigger,
                name='PKB Data Fortress Pipeline',
                id='pkb_fortress_main',
                replace_existing=True
            )
            
            logger.info(f"✓ Scheduler configured for daily 12:05 AM IST")
            
            self.scheduler.start()
            logger.info("✓ Scheduler started (running in background)")
            
            return True
        
        except Exception as e:
            logger.error(f"✗ Error starting scheduler: {e}")
            return False
    
    def stop(self):
        """Stop the scheduler"""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("✓ Scheduler stopped")


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

def main():
    """Main entry point"""
    
    logger.info("\n" + "="*80)
    logger.info("🏰 PKB DATA FORTRESS - MODULE 1")
    logger.info("="*80)
    logger.info(f"Run Mode: {config.RUN_MODE}")
    logger.info(f"Auto Scheduler Enabled: {config.ENABLE_AUTO_SCHEDULER}")
    logger.info("="*80 + "\n")
    
    # Create orchestrator
    orchestrator = DataFortressOrchestrator()
    
    # Run once immediately
    logger.info("Running pipeline immediately (first run)...")
    orchestrator.run_complete_pipeline()
    
    # Setup scheduler for future runs
    if config.ENABLE_AUTO_SCHEDULER:
        logger.info("\n⏰ Setting up background scheduler...")
        scheduler = DataFortressScheduler()
        
        if scheduler.start(orchestrator):
            logger.info("✓ Scheduler running - next run at 12:05 AM IST")
            
            try:
                # Keep the program running
                logger.info("Press Ctrl+C to stop the scheduler")
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                logger.info("\n🛑 Shutting down...")
                scheduler.stop()
                logger.info("✓ Shutdown complete")
        else:
            logger.error("✗ Failed to start scheduler")
    else:
        logger.info("⏰ Auto scheduler disabled (use ENABLE_AUTO_SCHEDULER=True for background runs)")
        logger.info("✓ Pipeline completed")


if __name__ == '__main__':
    main()

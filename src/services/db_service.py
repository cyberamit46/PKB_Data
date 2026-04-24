"""
Database Service - Uses Supabase REST API (HTTPS) instead of direct PostgreSQL
This bypasses the port 5432 networking bottleneck!
"""

import os
import hashlib
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from decimal import Decimal

try:
    from supabase import create_client
except ImportError:
    raise ImportError("Install supabase: pip install supabase")

from src.models.schemas import (
    InvestorProfileCreate,
    FolioCreate,
    PortfolioHoldingCreate,
    PortfolioTransactionCreate,
    EmailSyncLogCreate,
    SyncConfigCreate,
    InvestorProfile,
    Folio,
    PortfolioTransaction,
)

logger = logging.getLogger(__name__)

# Load environment
env_path = Path(__file__).parent.parent.parent / "Resources" / ".env"
load_dotenv(dotenv_path=env_path)

SUPABASE_URL = os.getenv('SUPABASE_URL')
SUPABASE_SERVICE_ROLE_KEY = os.getenv('SUPABASE_SERVICE_ROLE_KEY')

if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
    raise ValueError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in .env")


class SupabaseService:
    """
    Supabase database service using REST API (HTTPS)
    
    This avoids the port 5432 bottleneck by using Supabase's REST endpoints
    instead of direct PostgreSQL connections.
    """
    
    def __init__(self):
        """Initialize Supabase client with service role key (bypasses RLS)"""
        self.supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
        logger.info("✓ Supabase REST API client initialized with service role key")
    
    # ========================================================================
    # INVESTOR PROFILES
    # ========================================================================
    
    def create_or_update_investor(self, investor: InvestorProfileCreate) -> Dict[str, Any]:
        """Create or update investor profile via REST API"""
        try:
            data = investor.model_dump()
            data['updated_at'] = datetime.utcnow().isoformat()
            
            # Upsert (insert or update)
            response = self.supabase.table('investor_profiles').upsert(data).execute()
            
            logger.info(f"✓ Investor {investor.pan} stored to Supabase")
            return response.data[0] if response.data else {}
        except Exception as e:
            logger.error(f"✗ Error storing investor {investor.pan}: {e}")
            raise
    
    def get_investor(self, pan: str) -> Optional[Dict[str, Any]]:
        """Fetch investor profile from Supabase"""
        try:
            response = self.supabase.table('investor_profiles').select('*').eq('pan', pan).execute()
            return response.data[0] if response.data else None
        except Exception as e:
            logger.error(f"✗ Error fetching investor {pan}: {e}")
            return None
    
    # ========================================================================
    # FOLIOS
    # ========================================================================
    
    def create_folio(self, folio: FolioCreate) -> Dict[str, Any]:
        """Create folio via REST API"""
        try:
            data = folio.model_dump()
            response = self.supabase.table('folios').insert(data).execute()
            
            logger.info(f"✓ Folio {folio.folio_number} created in Supabase")
            return response.data[0] if response.data else {}
        except Exception as e:
            logger.error(f"✗ Error creating folio {folio.folio_number}: {e}")
            raise
    
    # ========================================================================
    # PORTFOLIO TRANSACTIONS - WITH IDEMPOTENCY HASH
    # ========================================================================
    
    @staticmethod
    def generate_transaction_hash(rta_ref: str, folio: str, date: str, amount: str) -> str:
        """
        Generate SHA256 hash for transaction idempotency
        
        Formula: SHA256(RTA_REF + FOLIO + DATE + AMOUNT)
        """
        data = f"{rta_ref}{folio}{date}{amount}"
        return hashlib.sha256(data.encode()).hexdigest()
    
    def create_transaction(self, transaction: PortfolioTransactionCreate) -> Dict[str, Any]:
        """
        Create portfolio transaction with idempotency guarantee
        
        If transaction_hash already exists, it won't create a duplicate!
        """
        try:
            data = transaction.model_dump()
            
            # Hash should already be computed by caller, but verify it
            if not data.get('transaction_hash'):
                data['transaction_hash'] = self.generate_transaction_hash(
                    str(data['rta_ref_number']),
                    data['folio'],
                    data['transaction_date'].isoformat(),
                    str(data['amount'])
                )
            
            # Try to insert - if hash exists, it will fail gracefully
            response = self.supabase.table('portfolio_transactions').insert(data).execute()
            
            logger.info(f"✓ Transaction {transaction.rta_ref_number} stored (Hash: {data['transaction_hash'][:8]}...)")
            return response.data[0] if response.data else {}
        except Exception as e:
            # Expected error if duplicate hash
            if "unique" in str(e).lower() or "duplicate" in str(e).lower():
                logger.info(f"ℹ Transaction {transaction.rta_ref_number} already exists (idempotent)")
                return {}
            logger.error(f"✗ Error storing transaction {transaction.rta_ref_number}: {e}")
            raise
    
    def upsert_transaction(self, transaction: PortfolioTransactionCreate) -> Dict[str, Any]:
        """
        Upsert (insert or update) transaction based on hash
        
        This ensures idempotency: same transaction won't be duplicated
        """
        try:
            data = transaction.model_dump()
            
            # Ensure hash exists
            if not data.get('transaction_hash'):
                data['transaction_hash'] = self.generate_transaction_hash(
                    str(data['rta_ref_number']),
                    data['folio'],
                    data['transaction_date'].isoformat(),
                    str(data['amount'])
                )
            
            # Upsert on transaction_hash UNIQUE constraint
            response = self.supabase.table('portfolio_transactions').upsert(
                data,
                ignore_duplicates=True
            ).execute()
            
            logger.info(f"✓ Transaction {transaction.rta_ref_number} upserted")
            return response.data[0] if response.data else {}
        except Exception as e:
            logger.error(f"✗ Error upserting transaction {transaction.rta_ref_number}: {e}")
            raise
    
    # ========================================================================
    # PORTFOLIO HOLDINGS
    # ========================================================================
    
    def create_holding(self, holding: PortfolioHoldingCreate) -> Dict[str, Any]:
        """Create portfolio holding via REST API"""
        try:
            data = holding.model_dump()
            response = self.supabase.table('portfolio_holdings').insert(data).execute()
            
            logger.info(f"✓ Holding {holding.scheme_name} created for folio {holding.folio}")
            return response.data[0] if response.data else {}
        except Exception as e:
            logger.error(f"✗ Error creating holding: {e}")
            raise
    
    # ========================================================================
    # EMAIL SYNC LOG
    # ========================================================================
    
    def log_email_sync(self, log: EmailSyncLogCreate) -> Dict[str, Any]:
        """Log email processing for audit trail"""
        try:
            data = log.model_dump()
            response = self.supabase.table('email_sync_log').insert(data).execute()
            
            logger.info(f"✓ Email sync logged (UID: {log.email_uid[:16]}...)")
            return response.data[0] if response.data else {}
        except Exception as e:
            logger.error(f"✗ Error logging email sync: {e}")
            raise
    
    def is_email_processed(self, email_uid: str) -> bool:
        """Check if email has already been processed"""
        try:
            response = self.supabase.table('email_sync_log').select('id').eq('email_uid', email_uid).execute()
            return len(response.data) > 0
        except Exception as e:
            logger.error(f"✗ Error checking email status: {e}")
            return False
    
    # ========================================================================
    # SYNC CONFIG
    # ========================================================================
    
    def save_sync_config(self, config: SyncConfigCreate) -> Dict[str, Any]:
        """Save sync configuration with encrypted password"""
        try:
            from cryptography.fernet import Fernet
            
            data = config.model_dump(exclude={'imap_password'})
            
            # Encrypt password
            # In production, use AWS Secrets Manager or similar
            cipher_suite = Fernet(os.getenv('ENCRYPTION_KEY', b'').encode() if os.getenv('ENCRYPTION_KEY') else Fernet.generate_key())
            encrypted_pwd = cipher_suite.encrypt(config.imap_password.encode()).decode()
            data['imap_password_encrypted'] = encrypted_pwd
            
            response = self.supabase.table('sync_config').upsert(data).execute()
            
            logger.info(f"✓ Sync config for PAN {config.pan} saved")
            return response.data[0] if response.data else {}
        except Exception as e:
            logger.error(f"✗ Error saving sync config: {e}")
            raise
    
    # ========================================================================
    # BATCH OPERATIONS
    # ========================================================================
    
    def insert_portfolio_holdings_batch(self, holdings: List[PortfolioHoldingCreate]) -> List[Dict[str, Any]]:
        """Insert multiple holdings in batch"""
        try:
            data_list = [h.model_dump() for h in holdings]
            response = self.supabase.table('portfolio_holdings').insert(data_list).execute()
            
            logger.info(f"✓ {len(holdings)} portfolio holdings inserted")
            return response.data if response.data else []
        except Exception as e:
            logger.error(f"✗ Error batch inserting holdings: {e}")
            raise
    
    def insert_transactions_batch(self, transactions: List[PortfolioTransactionCreate]) -> List[Dict[str, Any]]:
        """Insert multiple transactions in batch with idempotency"""
        try:
            data_list = []
            for txn in transactions:
                data = txn.model_dump()
                
                # Ensure hash exists
                if not data.get('transaction_hash'):
                    data['transaction_hash'] = self.generate_transaction_hash(
                        str(data['rta_ref_number']),
                        data['folio'],
                        data['transaction_date'].isoformat(),
                        str(data['amount'])
                    )
                
                data_list.append(data)
            
            response = self.supabase.table('portfolio_transactions').upsert(
                data_list,
                ignore_duplicates=True
            ).execute()
            
            logger.info(f"✓ {len(transactions)} transactions inserted/upserted")
            return response.data if response.data else []
        except Exception as e:
            logger.error(f"✗ Error batch inserting transactions: {e}")
            raise
    
    # ========================================================================
    # VERIFICATION
    # ========================================================================
    
    def verify_connection(self) -> bool:
        """Verify Supabase REST API connection"""
        try:
            # Try a simple query
            response = self.supabase.table('investor_profiles').select('COUNT(*)').execute()
            logger.info("✓ Supabase REST API connection verified")
            return True
        except Exception as e:
            logger.error(f"✗ Supabase connection failed: {e}")
            return False


# Singleton instance
_db_service: Optional[SupabaseService] = None


def get_db_service() -> SupabaseService:
    """Get or create database service singleton"""
    global _db_service
    if _db_service is None:
        _db_service = SupabaseService()
    return _db_service

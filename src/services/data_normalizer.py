"""
Data Normalizer Service - Maps DBF fields to Supabase schema and generates idempotency hashes
Handles field mapping, data type conversion, and ensures data consistency
"""

import hashlib
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, date
from decimal import Decimal
import re

from src.models.schemas import (
    InvestorProfileCreate,
    FolioCreate,
    PortfolioHoldingCreate,
    PortfolioTransactionCreate,
    PortfolioTransaction,
)

logger = logging.getLogger(__name__)


class FieldMapper:
    """Handles mapping between DBF field names and our schema fields"""
    
    # CAMS DBF Field Mappings
    CAMS_INVESTOR_FIELDS = {
        # Variant 1: Common names
        'PAN': 'pan',
        'pan_no': 'pan',
        'NAME': 'name',
        'inve_name': 'name',
        'INV_NAME': 'name',
        'EMAIL': 'email',
        'email_id': 'email',
        'Phone': 'phone',
        'PHONE_NO': 'phone',
        'DOB': 'dob',
        'KYC_Status': 'kyc_status',
        'kyc_status': 'kyc_status',
    }
    
    CAMS_FOLIO_FIELDS = {
        'Folio': 'folio_number',
        'folio_no': 'folio_number',
        'FOLIO_NO': 'folio_number',
        'AMC': 'amc_name',
        'amc_name': 'amc_name',
        'AMC_CODE': 'amc_code',
        'amc_code': 'amc_code',
        'PAN': 'pan',
        'Account_Status': 'account_status',
        'account_status': 'account_status',
    }
    
    CAMS_HOLDING_FIELDS = {
        'Folio': 'folio',
        'folio_no': 'folio',
        'FOLIO_NO': 'folio',
        'SchemeName': 'scheme_name',
        'scheme_name': 'scheme_name',
        'SCHEME_NAME': 'scheme_name',
        'ISIN': 'isin',
        'isin_code': 'isin',
        'SchemeCode': 'scheme_code',
        'scheme_code': 'scheme_code',
        'SCHEME_CODE': 'scheme_code',
        'Units': 'current_units',
        'UNITS': 'current_units',
        'units_held': 'current_units',
        'AvgNav': 'average_nav',
        'avg_nav': 'average_nav',
        'PRICING_NAV': 'average_nav',
        'CurrentNav': 'current_nav',
        'current_nav': 'current_nav',
        'AsOfDate': 'as_of_date',
        'as_of_date': 'as_of_date',
        'AS_OF_DATE': 'as_of_date',
    }
    
    CAMS_TRANSACTION_FIELDS = {
        'Folio': 'folio',
        'folio_no': 'folio',
        'FOLIO_NO': 'folio',
        'FOLIOCHK': 'folio',
        'TxnDate': 'transaction_date',
        'txn_date': 'transaction_date',
        'TRXN_DATE': 'transaction_date',
        'TRXN_DT': 'transaction_date',
        'transaction_date': 'transaction_date',
        'Amount': 'amount',
        'AMOUNT': 'amount',
        'TRXN_AMT': 'amount',
        'txn_amount': 'amount',
        'Units': 'units',
        'UNITS': 'units',
        'TRXN_UNITS': 'units',
        'units_allotted': 'units',
        'Nav': 'nav',
        'nav_price': 'nav',
        'PRICING_NAV': 'nav',
        'TRXN_NAV': 'nav',
        'TxnType': 'transaction_type',
        'txn_type': 'transaction_type',
        'TRANSACTION_TYPE': 'transaction_type',
        'TRXN_TYPE': 'transaction_type',
        'RtaRefNo': 'rta_ref_number',
        'rta_ref_no': 'rta_ref_number',
        'RTA_REF_NO': 'rta_ref_number',
        'TRXN_NO': 'rta_ref_number',
        'SchemeName': 'scheme_name',
        'scheme_name': 'scheme_name',
        'SCHEME_NAME': 'scheme_name',
        'SCHEME_NA': 'scheme_name',
        'ISIN': 'isin',
        'isin_code': 'isin',
        'SchemeCode': 'scheme_code',
        'scheme_code': 'scheme_code',
        'SCHEME_CODE': 'scheme_code',
        'Status': 'status',
        'STATUS': 'status',
        'transaction_status': 'status',
        'Narration': 'narration',
        'narration': 'narration',
        'NARRATION': 'narration',
    }
    
    TRANSACTION_TYPE_MAPPING = {
        # Purchase variants
        'P': 'Purchase', 'PUR': 'Purchase', 'PURCHASE': 'Purchase',
        'BUY': 'Purchase', 'BUY_SWITCH_IN': 'Purchase',
        # Redemption variants
        'R': 'Redemption', 'RED': 'Redemption', 'REDEMPTION': 'Redemption',
        'SELL': 'Redemption', 'SELL_SWITCH_OUT': 'Redemption',
        # SIP variants
        'SIP': 'SIP', 'SIP_REG': 'SIP',
        # STP variants
        'STP': 'STP',
        # Dividend variants
        'DIV': 'Dividend Payout', 'DIVIDEND': 'Dividend Payout', 'DIVIDEND_PAYOUT': 'Dividend Payout',
        'DIVIDEND_REINVESTMENT': 'Dividend Reinvestment',
        # Bonus variants
        'BONUS': 'Bonus', 'BON': 'Bonus',
        # Split variants
        'SPLIT': 'Split',
        # Merger variants
        'MERGER': 'Merger', 'CONSOLIDATION': 'Merger',
    }
    
    @staticmethod
    def map_field_value(raw_fields: Dict[str, Any], field_mapping: Dict[str, str], 
                       target_field: str) -> Optional[Any]:
        """
        Map a raw DBF field to our schema field
        
        Args:
            raw_fields: Raw DBF record
            field_mapping: Field mapping dictionary
            target_field: Our target field name
            
        Returns:
            Value or None if not found
        """
        # Find the raw field name that maps to target
        for raw_name, schema_name in field_mapping.items():
            if schema_name == target_field and raw_name in raw_fields:
                return raw_fields[raw_name]
        
        return None
    
    @staticmethod
    def find_dbf_field(raw_fields: Dict[str, Any], possible_names: List[str]) -> Optional[str]:
        """
        Find a DBF field by trying multiple possible names
        
        Args:
            raw_fields: Raw DBF record
            possible_names: List of field names to try
            
        Returns:
            Field value or None if not found
        """
        for name in possible_names:
            if name in raw_fields:
                return raw_fields[name]
            # Try case-insensitive
            for field_key in raw_fields.keys():
                if field_key.lower() == name.lower():
                    return raw_fields[field_key]
        
        return None
    
    @staticmethod
    def normalize_transaction_type(raw_type: str) -> str:
        """
        Normalize transaction type string to our standard types
        
        Args:
            raw_type: Raw transaction type from DBF
            
        Returns:
            Normalized transaction type
        """
        if not raw_type:
            return 'Purchase'  # Default
        
        upper_type = str(raw_type).upper().strip()
        
        # Direct match
        if upper_type in FieldMapper.TRANSACTION_TYPE_MAPPING:
            return FieldMapper.TRANSACTION_TYPE_MAPPING[upper_type]
        
        # Prefix match
        for key, value in FieldMapper.TRANSACTION_TYPE_MAPPING.items():
            if upper_type.startswith(key):
                return value
        
        # If not found, try to determine by content
        if 'BUY' in upper_type or 'PUR' in upper_type:
            return 'Purchase'
        elif 'RED' in upper_type or 'SELL' in upper_type:
            return 'Redemption'
        
        # Default
        return 'Purchase'
    
    @staticmethod
    def extract_pan_from_text(text: str) -> Optional[str]:
        """
        Extract PAN from text (format: AAAPL1234A)
        
        Args:
            text: Text possibly containing PAN
            
        Returns:
            PAN string or None
        """
        if not text:
            return None
        
        # PAN format: AAAPL1234A (2 alpha + 3 alpha + 1 S/H/etc + 4 digits + 1 alpha)
        pan_pattern = r'[A-Z]{5}[A-Z0-9]{4}[A-Z]'
        match = re.search(pan_pattern, str(text).upper())
        
        if match:
            return match.group()
        
        return None


class DataNormalizer:
    """
    Normalizes raw DBF data to our Pydantic schemas
    Handles field mapping, validation, and idempotency hash generation
    """
    
    def __init__(self, data_source: str = 'CAMS'):
        """
        Initialize normalizer
        
        Args:
            data_source: Either 'CAMS' or 'KFintech'
        """
        self.data_source = data_source
        logger.info(f"✓ DataNormalizer initialized for {data_source}")
    
    @staticmethod
    def generate_transaction_hash(rta_ref: str, folio: str, 
                                 date_val: str, amount: str) -> str:
        """
        Generate SHA256 hash for transaction idempotency
        
        Formula: SHA256(RTA_REF + FOLIO + DATE + AMOUNT)
        
        Args:
            rta_ref: RTA Reference Number
            folio: Folio Number
            date_val: Transaction Date (YYYY-MM-DD)
            amount: Transaction Amount
            
        Returns:
            64-character hex hash
        """
        data = f"{rta_ref}{folio}{date_val}{amount}"
        return hashlib.sha256(data.encode()).hexdigest()
    
    def normalize_investor(self, raw_record: Dict[str, Any]) -> Optional[InvestorProfileCreate]:
        """
        Normalize raw investor record to InvestorProfileCreate
        
        Args:
            raw_record: Raw DBF record
            
        Returns:
            InvestorProfileCreate or None if invalid
        """
        try:
            mapping = FieldMapper.CAMS_INVESTOR_FIELDS
            
            pan = FieldMapper.find_dbf_field(raw_record, ['PAN', 'pan_no', 'PAN_NO'])
            name = FieldMapper.find_dbf_field(raw_record, ['NAME', 'inve_name', 'INVE_NAME'])
            email = FieldMapper.find_dbf_field(raw_record, ['EMAIL', 'email_id', 'EMAIL_ID'])
            phone = FieldMapper.find_dbf_field(raw_record, ['Phone', 'PHONE_NO', 'phone_no'])
            
            if not pan or not name or not email:
                logger.warning(f"⚠ Missing required investor fields in record")
                return None
            
            # Validate PAN format
            pan = str(pan).strip().upper()
            if len(pan) != 10:
                logger.warning(f"⚠ Invalid PAN format: {pan}")
                return None
            
            return InvestorProfileCreate(
                pan=pan,
                name=str(name).strip(),
                email=str(email).strip(),
                phone=str(phone).strip() if phone else None,
                kyc_status='Verified',
                data_source=self.data_source
            )
        except Exception as e:
            logger.error(f"✗ Error normalizing investor: {e}")
            return None
    
    def normalize_folio(self, raw_record: Dict[str, Any]) -> Optional[FolioCreate]:
        """
        Normalize raw folio record to FolioCreate
        
        Args:
            raw_record: Raw DBF record
            
        Returns:
            FolioCreate or None if invalid
        """
        try:
            folio_no = FieldMapper.find_dbf_field(raw_record, ['Folio', 'folio_no', 'FOLIO_NO'])
            amc_name = FieldMapper.find_dbf_field(raw_record, ['AMC', 'amc_name', 'AMC_CODE'])
            pan = FieldMapper.find_dbf_field(raw_record, ['PAN', 'pan_no', 'PAN_NO'])
            
            if not folio_no or not amc_name or not pan:
                logger.warning(f"⚠ Missing required folio fields")
                return None
            
            pan = str(pan).strip().upper()
            if len(pan) != 10:
                return None
            
            return FolioCreate(
                folio_number=str(folio_no).strip(),
                amc_name=str(amc_name).strip(),
                pan=pan,
                data_source=self.data_source,
                account_status='Active'
            )
        except Exception as e:
            logger.error(f"✗ Error normalizing folio: {e}")
            return None
    
    def normalize_holding(self, raw_record: Dict[str, Any]) -> Optional[PortfolioHoldingCreate]:
        """
        Normalize raw holding record to PortfolioHoldingCreate
        
        Args:
            raw_record: Raw DBF record
            
        Returns:
            PortfolioHoldingCreate or None if invalid
        """
        try:
            folio = FieldMapper.find_dbf_field(raw_record, ['Folio', 'folio_no', 'FOLIO_NO'])
            scheme_name = FieldMapper.find_dbf_field(raw_record, ['SchemeName', 'scheme_name', 'SCHEME_NAME'])
            isin = FieldMapper.find_dbf_field(raw_record, ['ISIN', 'isin_code', 'ISIN_CODE'])
            scheme_code = FieldMapper.find_dbf_field(raw_record, ['SchemeCode', 'scheme_code', 'SCHEME_CODE'])
            units = FieldMapper.find_dbf_field(raw_record, ['Units', 'UNITS', 'units_held'])
            avg_nav = FieldMapper.find_dbf_field(raw_record, ['AvgNav', 'avg_nav', 'PRICING_NAV'])
            
            if not folio or not scheme_name or not units or not avg_nav:
                logger.warning(f"⚠ Missing required holding fields")
                return None
            
            return PortfolioHoldingCreate(
                folio=str(folio).strip(),
                scheme_name=str(scheme_name).strip(),
                isin=str(isin).strip() if isin else None,
                scheme_code=str(scheme_code).strip() if scheme_code else None,
                current_units=Decimal(str(units).strip()),
                average_nav=Decimal(str(avg_nav).strip()),
                data_source=self.data_source
            )
        except Exception as e:
            logger.error(f"✗ Error normalizing holding: {e}")
            return None
    
    def normalize_transaction(self, raw_record: Dict[str, Any]) -> Optional[PortfolioTransactionCreate]:
        """
        Normalize raw transaction record to PortfolioTransactionCreate
        
        CRITICAL: Generates idempotency hash!
        
        Args:
            raw_record: Raw DBF record
            
        Returns:
            PortfolioTransactionCreate or None if invalid
        """
        try:
            folio = FieldMapper.find_dbf_field(raw_record, ['Folio', 'folio_no', 'FOLIO_NO'])
            txn_date = FieldMapper.find_dbf_field(raw_record, ['TxnDate', 'txn_date', 'TRXN_DATE'])
            amount = FieldMapper.find_dbf_field(raw_record, ['Amount', 'AMOUNT', 'txn_amount'])
            units = FieldMapper.find_dbf_field(raw_record, ['Units', 'UNITS', 'units_allotted'])
            nav = FieldMapper.find_dbf_field(raw_record, ['Nav', 'nav_price', 'PRICING_NAV'])
            txn_type = FieldMapper.find_dbf_field(raw_record, ['TxnType', 'txn_type', 'TRANSACTION_TYPE'])
            rta_ref = FieldMapper.find_dbf_field(raw_record, ['RtaRefNo', 'rta_ref_no', 'RTA_REF_NO', 'TRXN_NO'])
            scheme_name = FieldMapper.find_dbf_field(raw_record, ['SchemeName', 'scheme_name', 'SCHEME_NAME'])
            isin = FieldMapper.find_dbf_field(raw_record, ['ISIN', 'isin_code', 'ISIN_CODE'])
            scheme_code = FieldMapper.find_dbf_field(raw_record, ['SchemeCode', 'scheme_code', 'SCHEME_CODE'])
            
            if not folio or not txn_date or not amount or not units or not nav or not rta_ref:
                logger.warning(f"⚠ Missing required transaction fields")
                return None
            
            # Normalize transaction type
            txn_type_normalized = FieldMapper.normalize_transaction_type(str(txn_type))
            
            # Ensure date is in YYYY-MM-DD format
            txn_date_str = str(txn_date).strip()
            if len(txn_date_str) == 8:
                # Convert DDMMYYYY to YYYY-MM-DD
                day = txn_date_str[0:2]
                month = txn_date_str[2:4]
                year = txn_date_str[4:8]
                txn_date_str = f"{year}-{month}-{day}"
            
            # Generate transaction hash for idempotency
            transaction_hash = self.generate_transaction_hash(
                rta_ref=str(rta_ref).strip(),
                folio=str(folio).strip(),
                date_val=txn_date_str,
                amount=str(amount).strip()
            )
            
            return PortfolioTransactionCreate(
                folio=str(folio).strip(),
                transaction_date=datetime.strptime(txn_date_str, '%Y-%m-%d').date(),
                amount=Decimal(str(amount).strip()),
                units=Decimal(str(units).strip()),
                nav=Decimal(str(nav).strip()),
                transaction_type=txn_type_normalized,
                rta_ref_number=str(rta_ref).strip(),
                transaction_hash=transaction_hash,
                scheme_name=str(scheme_name).strip() if scheme_name else None,
                isin=str(isin).strip() if isin else None,
                scheme_code=str(scheme_code).strip() if scheme_code else None,
                data_source=self.data_source,
                status='Processed'
            )
        except Exception as e:
            logger.error(f"✗ Error normalizing transaction: {e}")
            return None
    
    def normalize_holdings_batch(self, raw_holdings: List[Dict[str, Any]]) -> List[PortfolioHoldingCreate]:
        """
        Normalize list of holding records
        
        Args:
            raw_holdings: List of raw DBF holdings
            
        Returns:
            List of PortfolioHoldingCreate objects
        """
        normalized = []
        
        for i, record in enumerate(raw_holdings):
            try:
                holding = self.normalize_holding(record)
                if holding:
                    normalized.append(holding)
            except Exception as e:
                logger.warning(f"⚠ Skipped holding {i}: {e}")
        
        logger.info(f"✓ Normalized {len(normalized)}/{len(raw_holdings)} holdings")
        return normalized
    
    def normalize_transactions_batch(self, raw_transactions: List[Dict[str, Any]]) -> List[PortfolioTransactionCreate]:
        """
        Normalize list of transaction records
        
        Args:
            raw_transactions: List of raw DBF transactions
            
        Returns:
            List of PortfolioTransactionCreate objects
        """
        normalized = []
        
        for i, record in enumerate(raw_transactions):
            try:
                transaction = self.normalize_transaction(record)
                if transaction:
                    normalized.append(transaction)
            except Exception as e:
                logger.warning(f"⚠ Skipped transaction {i}: {e}")
        
        logger.info(f"✓ Normalized {len(normalized)}/{len(raw_transactions)} transactions")
        return normalized


def get_data_normalizer(data_source: str = 'CAMS') -> DataNormalizer:
    """
    Factory function to create DataNormalizer
    
    Args:
        data_source: Either 'CAMS' or 'KFintech'
        
    Returns:
        Initialized DataNormalizer instance
    """
    return DataNormalizer(data_source=data_source)

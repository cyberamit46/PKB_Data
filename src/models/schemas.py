"""
Data models and Pydantic schemas for PKB Data Fortress
"""

from datetime import datetime, date
from typing import Optional, List
from decimal import Decimal
from pydantic import BaseModel, Field, validator

# ============================================================================
# INVESTOR PROFILES
# ============================================================================

class InvestorProfileBase(BaseModel):
    """Base investor profile schema"""
    pan: str = Field(..., min_length=10, max_length=10, description="10-digit PAN")
    name: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., max_length=255)
    phone: Optional[str] = Field(None, max_length=12)
    dob: Optional[date] = None
    kyc_status: str = Field(default="Pending", description="Pending, Verified, Rejected")
    data_source: Optional[str] = Field(None, description="CAMS or KFintech")


class InvestorProfileCreate(InvestorProfileBase):
    """Schema for creating investor profile"""
    pass


class InvestorProfile(InvestorProfileBase):
    """Complete investor profile with timestamps"""
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# ============================================================================
# FOLIOS
# ============================================================================

class FolioBase(BaseModel):
    """Base folio schema"""
    folio_number: str = Field(..., max_length=50)
    amc_name: str = Field(..., max_length=255)
    amc_code: Optional[str] = Field(None, max_length=10)
    pan: str = Field(..., max_length=10, description="FK to investor_profiles")
    data_source: Optional[str] = None
    account_status: str = Field(default="Active")


class FolioCreate(FolioBase):
    """Schema for creating folio"""
    pass


class Folio(FolioBase):
    """Complete folio with timestamps"""
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# ============================================================================
# PORTFOLIO HOLDINGS
# ============================================================================

class PortfolioHoldingBase(BaseModel):
    """Base portfolio holding schema"""
    folio: str = Field(..., max_length=50, description="FK to folios")
    scheme_name: str = Field(..., max_length=500)
    isin: Optional[str] = Field(None, max_length=12)
    scheme_code: Optional[str] = Field(None, max_length=20)
    current_units: Decimal = Field(..., decimal_places=4)
    average_nav: Decimal = Field(..., decimal_places=4)
    current_nav: Optional[Decimal] = Field(None, decimal_places=4)
    current_value: Optional[Decimal] = Field(None, decimal_places=2)
    data_source: Optional[str] = None
    as_of_date: Optional[date] = None


class PortfolioHoldingCreate(PortfolioHoldingBase):
    """Schema for creating portfolio holding"""
    pass


class PortfolioHolding(PortfolioHoldingBase):
    """Complete portfolio holding with timestamps"""
    id: str  # UUID
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# ============================================================================
# PORTFOLIO TRANSACTIONS (CRITICAL FOR IDEMPOTENCY)
# ============================================================================

class PortfolioTransactionBase(BaseModel):
    """Base portfolio transaction schema"""
    folio: str = Field(..., max_length=50, description="FK to folios")
    transaction_date: date
    amount: Decimal = Field(..., decimal_places=2)
    units: Decimal = Field(..., decimal_places=4)
    nav: Decimal = Field(..., decimal_places=4)
    transaction_type: str = Field(
        ...,
        description="Purchase, Redemption, SIP, STP, Switch, Dividend Reinvestment, Bonus, Dividend Payout, Split, Merger"
    )
    rta_ref_number: str = Field(..., max_length=100, description="RTA reference from CAMS/KFintech")
    transaction_hash: str = Field(..., max_length=64, description="SHA256 hash for idempotency")
    scheme_name: Optional[str] = Field(None, max_length=500)
    isin: Optional[str] = Field(None, max_length=12)
    scheme_code: Optional[str] = Field(None, max_length=20)
    data_source: Optional[str] = None
    status: str = Field(default="Processed", description="Processed, Reversed, Pending")
    narration: Optional[str] = Field(None, max_length=500)

    @validator('transaction_type')
    def validate_transaction_type(cls, v):
        valid_types = {
            'Purchase', 'Redemption', 'SIP', 'STP', 'Switch',
            'Dividend Reinvestment', 'Bonus', 'Dividend Payout', 'Split', 'Merger'
        }
        if v not in valid_types:
            raise ValueError(f'Invalid transaction_type: {v}')
        return v


class PortfolioTransactionCreate(PortfolioTransactionBase):
    """Schema for creating portfolio transaction"""
    pass


class PortfolioTransaction(PortfolioTransactionBase):
    """Complete portfolio transaction with timestamps"""
    id: str  # UUID
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# ============================================================================
# EMAIL SYNC LOG
# ============================================================================

class EmailSyncLogBase(BaseModel):
    """Base email sync log schema"""
    email_uid: str = Field(..., max_length=255, description="Unique email UID from IMAP")
    sender_email: str = Field(..., max_length=255)
    subject: str = Field(..., max_length=500)
    received_date: datetime
    data_source: Optional[str] = None
    status: str = Field(default="Processed")
    error_message: Optional[str] = None
    file_name: Optional[str] = Field(None, max_length=255)
    file_size: Optional[int] = None
    pan_extracted: Optional[str] = Field(None, max_length=10)
    processed_at: Optional[datetime] = None


class EmailSyncLogCreate(EmailSyncLogBase):
    """Schema for creating email sync log"""
    pass


class EmailSyncLog(EmailSyncLogBase):
    """Complete email sync log with timestamps"""
    id: str  # UUID
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# ============================================================================
# SYNC CONFIG
# ============================================================================

class SyncConfigBase(BaseModel):
    """Base sync config schema"""
    pan: str = Field(..., max_length=10, description="FK to investor_profiles")
    imap_host: str = Field(..., max_length=255)
    imap_port: int = Field(..., ge=1, le=65535)
    imap_email: str = Field(..., max_length=255)
    zip_password: Optional[str] = Field(None, max_length=100)
    sync_enabled: bool = Field(default=True)
    last_sync_date: Optional[datetime] = None
    sync_frequency: str = Field(default="Daily")


class SyncConfigCreate(BaseModel):
    """Schema for creating sync config (without encrypted password)"""
    pan: str = Field(..., max_length=10)
    imap_host: str = Field(..., max_length=255)
    imap_port: int = Field(..., ge=1, le=65535)
    imap_email: str = Field(..., max_length=255)
    imap_password: str = Field(..., description="Will be encrypted before storage")
    zip_password: Optional[str] = None
    sync_enabled: bool = Field(default=True)
    sync_frequency: str = Field(default="Daily")


class SyncConfig(SyncConfigBase):
    """Complete sync config with timestamps"""
    id: str  # UUID
    imap_password_encrypted: str = Field(..., description="Encrypted password - never returned")
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
        # Don't expose encrypted password
        fields = {
            'imap_password_encrypted': {'exclude': True}
        }

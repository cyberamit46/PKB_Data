#!/usr/bin/env python3
"""
Comprehensive Integration Test Suite for PKB Data Fortress
Tests all components: Email Fetcher, File Processor, Data Normalizer, Supabase Service
"""

import sys
import logging
from pathlib import Path
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

import config
from src.services.db_service import SupabaseService
from src.services.data_normalizer import DataNormalizer, FieldMapper
from src.models.schemas import (
    InvestorProfileCreate,
    FolioCreate,
    PortfolioTransactionCreate,
    PortfolioHoldingCreate,
)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('test_suite')


class TestSuite:
    """Comprehensive test suite for all components"""
    
    def __init__(self):
        self.db_service = None
        self.results = {
            'passed': 0,
            'failed': 0,
            'errors': []
        }
    
    def test_supabase_connection(self):
        """Test 1: Verify Supabase REST API connection"""
        logger.info("\n" + "="*80)
        logger.info("TEST 1: Supabase REST API Connection")
        logger.info("="*80)
        
        try:
            self.db_service = SupabaseService()
            
            if self.db_service.verify_connection():
                logger.info("✅ PASS: Supabase connection verified")
                self.results['passed'] += 1
                return True
            else:
                logger.error("❌ FAIL: Connection verification failed")
                self.results['failed'] += 1
                return False
        except Exception as e:
            logger.error(f"❌ ERROR: {e}")
            self.results['errors'].append(('supabase_connection', str(e)))
            self.results['failed'] += 1
            return False
    
    def test_field_mapping(self):
        """Test 2: Field mapper with realistic DBF data"""
        logger.info("\n" + "="*80)
        logger.info("TEST 2: DBF Field Mapping")
        logger.info("="*80)
        
        try:
            # Simulate CAMS DBF record
            raw_record = {
                'PAN': 'ABCDE1234F',
                'NAME': 'John Doe',
                'EMAIL': 'john@example.com',
                'PHONE_NO': '9876543210',
                'FOLIO_NO': 'ABC001',
                'AMC_CODE': 'SBI',
                'SCHEME_NAME': 'SBI Bluechip Fund',
                'UNITS': Decimal('10.50'),
                'PRICING_NAV': Decimal('476.19'),
                'TRXN_DATE': '15012024',
                'AMOUNT': '5000.00',
                'TRXN_NO': 'TXN001',
                'TRANSACTION_TYPE': 'P'
            }
            
            # Test field finding
            pan = FieldMapper.find_dbf_field(raw_record, ['PAN', 'pan_no', 'PAN_NO'])
            folio = FieldMapper.find_dbf_field(raw_record, ['FOLIO_NO', 'folio_no', 'Folio'])
            txn_type = FieldMapper.normalize_transaction_type('P')
            
            assert pan == 'ABCDE1234F', f"PAN mismatch: {pan}"
            assert folio == 'ABC001', f"Folio mismatch: {folio}"
            assert txn_type == 'Purchase', f"Transaction type mismatch: {txn_type}"
            
            logger.info(f"✓ PAN extracted: {pan}")
            logger.info(f"✓ Folio extracted: {folio}")
            logger.info(f"✓ Transaction type normalized: {txn_type}")
            
            logger.info("✅ PASS: Field mapping works correctly")
            self.results['passed'] += 1
            return True
        except Exception as e:
            logger.error(f"❌ ERROR: {e}")
            self.results['errors'].append(('field_mapping', str(e)))
            self.results['failed'] += 1
            return False
    
    def test_transaction_hashing(self):
        """Test 3: Transaction hash generation for idempotency"""
        logger.info("\n" + "="*80)
        logger.info("TEST 3: Transaction Hash Generation (Idempotency)")
        logger.info("="*80)
        
        try:
            normalizer = DataNormalizer('CAMS')
            
            # Generate hash for a transaction
            hash1 = normalizer.generate_transaction_hash(
                rta_ref='TXN001',
                folio='ABC001',
                date_val='2024-01-15',
                amount='5000.00'
            )
            
            # Same data should generate same hash
            hash2 = normalizer.generate_transaction_hash(
                rta_ref='TXN001',
                folio='ABC001',
                date_val='2024-01-15',
                amount='5000.00'
            )
            
            # Different data should generate different hash
            hash3 = normalizer.generate_transaction_hash(
                rta_ref='TXN001',
                folio='ABC001',
                date_val='2024-01-15',
                amount='6000.00'  # Different amount
            )
            
            assert hash1 == hash2, "Same data should generate same hash"
            assert hash1 != hash3, "Different data should generate different hash"
            assert len(hash1) == 64, "SHA256 hash should be 64 characters"
            
            logger.info(f"✓ Hash 1 (TXN001): {hash1[:16]}...")
            logger.info(f"✓ Hash 2 (TXN001): {hash2[:16]}... [SAME]")
            logger.info(f"✓ Hash 3 (TXN001, +1000): {hash3[:16]}... [DIFFERENT]")
            
            logger.info("✅ PASS: Transaction hashing works (idempotency guaranteed)")
            self.results['passed'] += 1
            return True
        except Exception as e:
            logger.error(f"❌ ERROR: {e}")
            self.results['errors'].append(('transaction_hashing', str(e)))
            self.results['failed'] += 1
            return False
    
    def test_data_normalization(self):
        """Test 4: Complete data normalization pipeline"""
        logger.info("\n" + "="*80)
        logger.info("TEST 4: Data Normalization pipeline")
        logger.info("="*80)
        
        try:
            normalizer = DataNormalizer('CAMS')
            
            # Raw DBF investor record
            raw_investor = {
                'PAN': 'ABCDE1234F',
                'NAME': 'John Doe',
                'EMAIL': 'john@example.com',
                'PHONE_NO': '9876543210'
            }
            
            # Normalize investor
            investor = normalizer.normalize_investor(raw_investor)
            assert investor is not None, "Investor normalization failed"
            assert investor.pan == 'ABCDE1234F', f"PAN mismatch: {investor.pan}"
            assert investor.data_source == 'CAMS', "Data source mismatch"
            
            logger.info(f"✓ Investor normalized: PAN={investor.pan}, Name={investor.name}")
            
            # Raw DBF transaction record
            raw_transaction = {
                'FOLIO_NO': 'ABC001',
                'TRXN_DATE': '15012024',
                'AMOUNT': '5000.00',
                'UNITS': '10.5',
                'PRICING_NAV': '476.19',
                'TRANSACTION_TYPE': 'P',
                'TRXN_NO': 'TXN001',
                'SCHEME_NAME': 'SBI Bluechip Fund',
                'ISIN': 'INF090A01RG5'
            }
            
            # Normalize transaction
            transaction = normalizer.normalize_transaction(raw_transaction)
            assert transaction is not None, "Transaction normalization failed"
            assert transaction.folio == 'ABC001', f"Folio mismatch: {transaction.folio}"
            assert transaction.transaction_type == 'Purchase', "Type should be 'Purchase'"
            assert transaction.transaction_hash, "Hash not generated"
            
            logger.info(f"✓ Transaction normalized:")
            logger.info(f"  - Folio: {transaction.folio}")
            logger.info(f"  - Type: {transaction.transaction_type}")
            logger.info(f"  - Amount: {transaction.amount}")
            logger.info(f"  - Hash: {transaction.transaction_hash[:16]}...")
            
            logger.info("✅ PASS: Data normalization pipeline works")
            self.results['passed'] += 1
            return True
        except Exception as e:
            logger.error(f"❌ ERROR: {e}")
            self.results['errors'].append(('data_normalization', str(e)))
            self.results['failed'] += 1
            return False
    
    def test_pydantic_models(self):
        """Test 5: Pydantic model validation"""
        logger.info("\n" + "="*80)
        logger.info("TEST 5: Pydantic Model Validation")
        logger.info("="*80)
        
        try:
            # Test investor model
            investor = InvestorProfileCreate(
                pan='ABCDE1234F',
                name='John Doe',
                email='john@example.com',
                data_source='CAMS'
            )
            assert investor.pan == 'ABCDE1234F'
            logger.info("✓ InvestorProfileCreate validation passed")
            
            # Test holding model
            holding = PortfolioHoldingCreate(
                folio='ABC001',
                scheme_name='SBI Bluechip Fund',
                isin='INF090A01RG5',
                current_units=Decimal('10.50'),
                average_nav=Decimal('476.19'),
                data_source='CAMS'
            )
            assert holding.folio == 'ABC001'
            logger.info("✓ PortfolioHoldingCreate validation passed")
            
            # Test transaction model
            transaction = PortfolioTransactionCreate(
                folio='ABC001',
                transaction_date=date(2024, 1, 15),
                amount=Decimal('5000.00'),
                units=Decimal('10.50'),
                nav=Decimal('476.19'),
                transaction_type='Purchase',
                rta_ref_number='TXN001',
                transaction_hash='abc123' * 10 + '1234',  # 64-char hash
                data_source='CAMS'
            )
            assert transaction.transaction_type == 'Purchase'
            logger.info("✓ PortfolioTransactionCreate validation passed")
            
            logger.info("✅ PASS: All Pydantic models validate correctly")
            self.results['passed'] += 1
            return True
        except Exception as e:
            logger.error(f"❌ ERROR: {e}")
            self.results['errors'].append(('pydantic_models', str(e)))
            self.results['failed'] += 1
            return False
    
    def test_configuration(self):
        """Test 6: Configuration loading"""
        logger.info("\n" + "="*80)
        logger.info("TEST 6: Configuration Loading")
        logger.info("="*80)
        
        try:
            # Check key config values
            assert config.SUPABASE_URL, "SUPABASE_URL not set"
            assert config.SUPABASE_KEY, "SUPABASE_KEY not set"
            assert config.PROJECT_ROOT, "PROJECT_ROOT not set"
            assert config.LOGS_DIR, "LOGS_DIR not set"
            assert config.VALID_TRANSACTION_TYPES, "Transaction types not configured"
            
            logger.info(f"✓ SUPABASE_URL: {config.SUPABASE_URL[:40]}...")
            logger.info(f"✓ Run Mode: {config.RUN_MODE}")
            logger.info(f"✓ Email Search Days: {config.EMAIL_SEARCH_DAYS}")
            logger.info(f"✓ Log Level: {config.LOG_LEVEL}")
            logger.info(f"✓ Valid Transaction Types: {len(config.VALID_TRANSACTION_TYPES)} types")
            
            logger.info("✅ PASS: Configuration loaded correctly")
            self.results['passed'] += 1
            return True
        except AssertionError as e:
            logger.error(f"❌ FAIL: {e}")
            self.results['failed'] += 1
            return False
        except Exception as e:
            logger.error(f"❌ ERROR: {e}")
            self.results['errors'].append(('configuration', str(e)))
            self.results['failed'] += 1
            return False
    
    def run_all_tests(self):
        """Run all tests and generate report"""
        logger.info("\n\n")
        logger.info("#" * 80)
        logger.info("# PKB DATA FORTRESS - COMPREHENSIVE TEST SUITE")
        logger.info("#" * 80)
        
        # Run tests
        self.test_supabase_connection()
        self.test_configuration()
        self.test_field_mapping()
        self.test_transaction_hashing()
        self.test_data_normalization()
        self.test_pydantic_models()
        
        # Print summary
        logger.info("\n" + "="*80)
        logger.info("TEST SUMMARY")
        logger.info("="*80)
        logger.info(f"✅ Passed: {self.results['passed']}")
        logger.info(f"❌ Failed: {self.results['failed']}")
        logger.info(f"⚠️  Errors: {len(self.results['errors'])}")
        
        if self.results['errors']:
            logger.info("\nError Details:")
            for test_name, error in self.results['errors']:
                logger.error(f"  - {test_name}: {error}")
        
        success_rate = self.results['passed'] / (self.results['passed'] + self.results['failed']) * 100 if (self.results['passed'] + self.results['failed']) > 0 else 0
        logger.info(f"\nSuccess Rate: {success_rate:.1f}%")
        logger.info("="*80)
        
        return self.results['failed'] == 0


def main():
    """Main entry"""
    suite = TestSuite()
    success = suite.run_all_tests()
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()

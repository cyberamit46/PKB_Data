"""
File Processor Service - Extracts password-protected ZIPs and parses DBF files
Handles decryption, file extraction, and DBF parsing to Python dictionaries
"""

import logging
import os
from io import BytesIO
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import tempfile
import shutil

try:
    import pyzipper
except ImportError:
    raise ImportError("Install pyzipper: pip install pyzipper")

try:
    import dbfread
except ImportError:
    raise ImportError("Install dbfread: pip install dbfread")

logger = logging.getLogger(__name__)


class FileProcessor:
    """
    Processes email attachments: extracts password-protected ZIPs and parses DBF files
    
    Key Features:
    - Decrypts AES/ZipCrypto password-protected ZIP files using pyzipper
    - Extracts DBF files from ZIPs
    - Parses DBF records to Python dicts or Pandas DataFrames
    - Identifies holdings vs transaction files automatically
    - Handles temporary file cleanup
    """
    
    # Common DBF filename patterns for CAMS/KFintech
    HOLDINGS_PATTERNS = [
        'investor', 'holding', 'portfolio', 'master',
        'scheme_holding', 'current_holding'
    ]
    
    TRANSACTION_PATTERNS = [
        'transaction', 'tranx', 'trn', 'txn', 'statement',
        'statement_transaction', 'holdings_transaction'
    ]
    
    def __init__(self, temp_dir: Optional[str] = None):
        """
        Initialize file processor
        
        Args:
            temp_dir: Temporary directory for extracting files
                     (default: system temp directory)
        """
        self.temp_dir = temp_dir or tempfile.gettempdir()
        logger.info(f"✓ FileProcessor initialized (temp dir: {self.temp_dir})")
    
    @staticmethod
    def extract_zip_encrypted(zip_content: BytesIO, password: str, 
                             output_dir: str) -> bool:
        """
        Extract password-protected ZIP file using pyzipper
        
        Args:
            zip_content: BytesIO object containing ZIP file
            password: Password for ZIP (usually PAN)
            output_dir: Directory to extract files to
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Convert password to bytes if needed
            if isinstance(password, str):
                password = password.encode()
            
            # pyzipper handles AES and ZipCrypto encryption
            with pyzipper.AESZipFile(zip_content) as zip_file:
                # Try to set password
                zip_file.setpassword(password)
                
                # Extract all files
                zip_file.extractall(output_dir)
                
                logger.info(f"✓ ZIP extracted to {output_dir}")
                return True
        except Exception as e:
            logger.error(f"✗ ZIP extraction failed: {e}")
            return False
    
    @staticmethod
    def find_dbf_files(directory: str) -> List[str]:
        """
        Find all DBF files in directory
        
        Args:
            directory: Directory to search
            
        Returns:
            List of absolute paths to DBF files
        """
        dbf_files = []
        
        try:
            for root, dirs, files in os.walk(directory):
                for file in files:
                    if file.lower().endswith('.dbf'):
                        full_path = os.path.join(root, file)
                        dbf_files.append(full_path)
                        logger.info(f"Found DBF file: {file}")
            
            if not dbf_files:
                logger.warning(f"⚠ No DBF files found in {directory}")
            
            return dbf_files
        except Exception as e:
            logger.error(f"✗ Error scanning for DBF files: {e}")
            return []
    
    @staticmethod
    def parse_dbf_to_dicts(dbf_path: str) -> List[Dict[str, Any]]:
        """
        Parse DBF file to list of dictionaries
        
        Args:
            dbf_path: Path to DBF file
            
        Returns:
            List of record dictionaries
        """
        records = []
        
        try:
            # Open DBF file
            table = dbfread.DBF(dbf_path)
            
            # Convert each record to dictionary
            for record in table:
                # Convert record OrderedDict to regular dict
                record_dict = dict(record)
                records.append(record_dict)
            
            logger.info(f"✓ Parsed {len(records)} records from {Path(dbf_path).name}")
            return records
        except Exception as e:
            logger.error(f"✗ Error parsing DBF file {dbf_path}: {e}")
            return []
    
    @staticmethod
    def parse_dbf_to_dataframe(dbf_path: str) -> Optional[Dict]:
        """
        Parse DBF file to dictionary format (pandas not available)
        
        Args:
            dbf_path: Path to DBF file
            
        Returns:
            List of records as dicts
        """
        try:
            records = FileProcessor.parse_dbf_to_dicts(dbf_path)
            if records:
                return {'records': records}
            return None
        except Exception as e:
            logger.error(f"✗ Error converting DBF: {e}")
            return None
    
    @staticmethod
    def classify_dbf_file(filename: str) -> str:
        """
        Classify DBF file as 'holdings', 'transactions', or 'unknown'
        
        Args:
            filename: DBF filename
            
        Returns:
            Classification string
        """
        filename_lower = filename.lower()
        
        # Check transaction patterns first (more specific)
        for pattern in FileProcessor.TRANSACTION_PATTERNS:
            if pattern in filename_lower:
                return 'transactions'
        
        # Check holdings patterns
        for pattern in FileProcessor.HOLDINGS_PATTERNS:
            if pattern in filename_lower:
                return 'holdings'
        
        return 'unknown'
    
    def process_zip_file(self, zip_content: BytesIO, password: str, 
                        data_source: str = 'CAMS') -> Dict[str, Any]:
        """
        Complete ZIP processing workflow:
        1. Extract password-protected ZIP
        2. Find DBF files
        3. Parse into holdings and transactions
        
        Args:
            zip_content: BytesIO object with ZIP file
            password: Password (usually PAN)
            data_source: 'CAMS' or 'KFintech'
            
        Returns:
            Dictionary with:
            {
                'holdings': [list of holding records],
                'transactions': [list of transaction records],
                'metadata': {source, num_files, success}
            }
        """
        result = {
            'holdings': [],
            'transactions': [],
            'metadata': {
                'data_source': data_source,
                'files_processed': 0,
                'total_records': 0,
                'success': False,
                'error': None
            }
        }
        
        # Create temporary extract directory
        extract_dir = os.path.join(self.temp_dir, f'zip_extract_{id(zip_content)}')
        
        try:
            # Ensure clean directory
            if os.path.exists(extract_dir):
                shutil.rmtree(extract_dir)
            os.makedirs(extract_dir, exist_ok=True)
            
            # Extract ZIP
            logger.info(f"🔍 Extracting {data_source} ZIP file...")
            if not self.extract_zip_encrypted(zip_content, password, extract_dir):
                result['metadata']['error'] = 'ZIP extraction failed'
                return result
            
            # Find DBF files
            dbf_files = self.find_dbf_files(extract_dir)
            if not dbf_files:
                result['metadata']['error'] = 'No DBF files found in ZIP'
                return result
            
            # Process each DBF file
            for dbf_path in dbf_files:
                filename = os.path.basename(dbf_path)
                classification = self.classify_dbf_file(filename)
                
                logger.info(f"📄 Processing {filename} ({classification})...")
                
                # Parse DBF to dictionaries
                records = self.parse_dbf_to_dicts(dbf_path)
                
                if not records:
                    continue
                
                # Classify and store
                if classification == 'holdings':
                    result['holdings'].extend(records)
                    logger.info(f"✓ Added {len(records)} holding records")
                elif classification == 'transactions':
                    result['transactions'].extend(records)
                    logger.info(f"✓ Added {len(records)} transaction records")
                else:
                    # Unknown - try to guess based on structure
                    if 'UNITS' in records[0] or 'QTY' in records[0]:
                        result['holdings'].extend(records)
                    else:
                        result['transactions'].extend(records)
                
                result['metadata']['files_processed'] += 1
                result['metadata']['total_records'] += len(records)
            
            result['metadata']['success'] = True
            logger.info(f"✅ ZIP processing complete: {result['metadata']['files_processed']} files, "
                       f"{result['metadata']['total_records']} total records")
            
            return result
        
        except Exception as e:
            logger.error(f"✗ Error processing ZIP: {e}")
            result['metadata']['error'] = str(e)
            return result
        
        finally:
            # Cleanup temporary directory
            try:
                if os.path.exists(extract_dir):
                    shutil.rmtree(extract_dir)
                    logger.info(f"✓ Cleaned up temporary directory: {extract_dir}")
            except Exception as e:
                logger.warning(f"⚠ Could not clean up temp dir: {e}")
    
    def process_email_attachments(self, attachments: List[Dict[str, Any]], 
                                  password: str, 
                                  data_source: str = 'CAMS') -> Dict[str, Any]:
        """
        Process multiple email attachments
        
        Args:
            attachments: List of attachment dicts from EmailFetcher
            password: Password for all ZIPs (usually PAN)
            data_source: 'CAMS' or 'KFintech'
            
        Returns:
            Aggregated results with all holdings and transactions
        """
        aggregated = {
            'holdings': [],
            'transactions': [],
            'files_processed': 0,
            'data_source': data_source,
            'errors': []
        }
        
        for attachment in attachments:
            filename = attachment.get('filename', 'unknown')
            content = attachment.get('content')
            
            if not content:
                logger.warning(f"⚠ No content for attachment: {filename}")
                continue
            
            logger.info(f"\n📧 Processing attachment: {filename}")
            
            # Reset BytesIO position
            content.seek(0)
            
            # Process ZIP
            result = self.process_zip_file(content, password, data_source)
            
            if result['metadata']['success']:
                aggregated['holdings'].extend(result['holdings'])
                aggregated['transactions'].extend(result['transactions'])
                aggregated['files_processed'] += result['metadata']['files_processed']
            else:
                aggregated['errors'].append({
                    'file': filename,
                    'error': result['metadata']['error']
                })
        
        logger.info(f"\n✅ Total: {len(aggregated['holdings'])} holdings, "
                   f"{len(aggregated['transactions'])} transactions")
        
        return aggregated


def get_file_processor(temp_dir: Optional[str] = None) -> FileProcessor:
    """
    Factory function to create FileProcessor
    
    Args:
        temp_dir: Optional custom temp directory
        
    Returns:
        Initialized FileProcessor instance
    """
    return FileProcessor(temp_dir=temp_dir)

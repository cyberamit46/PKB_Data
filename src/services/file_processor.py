"""
File Processor Service - Extracts password-protected ZIPs and parses DBF files
Handles decryption, file extraction, and DBF parsing to Python dictionaries
"""

import logging
import os
import re
import requests
from io import BytesIO
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import tempfile
import shutil

# Import config for preset passwords
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import config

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
    
    def extract_kfin_download_links(self, email_content: str) -> List[str]:
        """
        Extract KFintech download links from email content
        
        Args:
            email_content: Email body text/HTML
            
        Returns:
            List of download URLs for .dbf files
        """
        links = []
        
        try:
            # Common patterns for KFintech download links
            patterns = [
                r'https?://[^\s<"]*\.dbf[^\s<"]*',
                r'https?://[^\s<"]*download[^\s<"]*',
                r'https?://[^\s<"]*kfintech[^\s<"]*',
                r'href=[\'"](https?://[^\'"]*\.dbf[^\'"]*)[\'"]',
                r'href=[\'"](https?://[^\'"]*download[^\'"]*)[\'"]',
                r'href=[\'"](https?://[^\'"]*)[\'"]',  # Catch all href links
                r'https?://[^\s<"]*',  # Catch all URLs
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, email_content, re.IGNORECASE)
                links.extend(matches)
            
            # Clean up duplicates and filter for relevant links
            unique_links = list(set(links))
            kfin_links = [link for link in unique_links if 
                         '.dbf' in link.lower() or 
                         'download' in link.lower() or 
                         'kfintech' in link.lower() or
                         'report' in link.lower() or
                         'ref.' in link.lower()]
            
            logger.info(f"Found {len(kfin_links)} KFintech download links")
            return kfin_links
            
        except Exception as e:
            logger.error(f"Error extracting KFintech links: {e}")
            return []
    
    def download_kfin_file(self, url: str, password: str = None) -> Optional[BytesIO]:
        """
        Download file from KFintech URL
        
        Args:
            url: Download URL
            password: Password for encrypted file (if needed)
            
        Returns:
            BytesIO object with file content
        """
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            
            content = BytesIO(response.content)
            logger.info(f"Downloaded file from {url} ({len(response.content)} bytes)")
            
            return content
            
        except Exception as e:
            logger.error(f"Error downloading from {url}: {e}")
            return None
    
    def process_csv_file(self, csv_content: BytesIO, password: str = None, 
                        data_source: str = 'KFintech') -> Dict[str, Any]:
        """
        Process CSV file (password-protected or regular):
        1. Handle password protection if needed
        2. Parse CSV data
        3. Convert to holdings and transactions format
        
        Args:
            csv_content: BytesIO object with CSV file
            password: Password for encrypted file (if needed)
            data_source: Data source identifier
            
        Returns:
            Dictionary with holdings, transactions, and metadata
        """
        import pandas as pd
        import zipfile
        import io
        
        result = {
            'holdings': [],
            'transactions': [],
            'metadata': {
                'data_source': data_source,
                'num_files': 0,
                'success': False,
                'error': None
            }
        }
        
        try:
            logger.info(f"Processing CSV file from {data_source}")
            
            # Reset file pointer
            csv_content.seek(0)
            
            # Try to detect if it's a password-protected ZIP containing CSV
            try:
                with zipfile.ZipFile(csv_content) as zip_file:
                    logger.info("Detected ZIP file containing CSV")
                    
                    # Use preset password if not provided
                    if not password:
                        password = self._get_preset_password(data_source)
                    
                    # Extract CSV files from ZIP
                    csv_files = [f for f in zip_file.namelist() if f.lower().endswith('.csv')]
                    
                    if csv_files:
                        for csv_file in csv_files:
                            try:
                                with zip_file.open(csv_file, pwd=password.encode()) as file:
                                    csv_data = file.read().decode('utf-8')
                                    df = pd.read_csv(io.StringIO(csv_data))
                                    
                                    # Process CSV data
                                    holdings, transactions = self._process_csv_dataframe(df, data_source)
                                    result['holdings'].extend(holdings)
                                    result['transactions'].extend(transactions)
                                    result['metadata']['num_files'] += 1
                                    
                            except Exception as e:
                                logger.error(f"Error processing CSV {csv_file}: {e}")
                                continue
                    else:
                        result['metadata']['error'] = "No CSV files found in ZIP"
                        return result
                        
            except (zipfile.BadZipFile, RuntimeError):
                # It's a direct CSV file, not a ZIP
                logger.info("Processing direct CSV file")
                
                try:
                    # Read CSV directly with multiple attempts
                    csv_content.seek(0)
                    csv_data = csv_content.read().decode('utf-8')
                    
                    # Try different CSV parsing options
                    df = None
                    for separator in [',', ';', '\t', '|']:
                        try:
                            df = pd.read_csv(io.StringIO(csv_data), sep=separator, on_bad_lines='skip')
                            if len(df.columns) > 1:  # Valid CSV found
                                break
                        except:
                            continue
                    
                    # If still not valid, try with different encodings
                    if df is None or len(df.columns) <= 1:
                        for encoding in ['utf-8', 'latin-1', 'cp1252']:
                            try:
                                csv_content.seek(0)
                                csv_data_alt = csv_content.read().decode(encoding)
                                df = pd.read_csv(io.StringIO(csv_data_alt), on_bad_lines='skip')
                                if len(df.columns) > 1:
                                    break
                            except:
                                continue
                    
                    if df is None or len(df.columns) <= 1:
                        # Try to parse as fixed-width or other format
                        logger.warning(f"CSV parsing failed, trying alternative parsing")
                        df = pd.read_csv(io.StringIO(csv_data), skip_blank_lines=True, on_bad_lines='skip')
                    
                    # Process CSV data
                    holdings, transactions = self._process_csv_dataframe(df, data_source)
                    result['holdings'] = holdings
                    result['transactions'] = transactions
                    result['metadata']['num_files'] = 1
                    
                except Exception as e:
                    logger.error(f"Error reading direct CSV: {e}")
                    result['metadata']['error'] = f"CSV reading error: {e}"
                    return result
            
            result['metadata']['success'] = True
            logger.info(f"✅ CSV processing complete: {result['metadata']['num_files']} files, "
                       f"{len(result['holdings'])} holdings, {len(result['transactions'])} transactions")
            
            return result
            
        except Exception as e:
            logger.error(f"✗ CSV processing failed: {e}")
            result['metadata']['error'] = str(e)
            return result
    
    def _process_csv_dataframe(self, df: pd.DataFrame, data_source: str) -> tuple:
        """
        Process CSV DataFrame and convert to holdings/transactions format
        
        Args:
            df: Pandas DataFrame with CSV data
            data_source: Data source identifier
            
        Returns:
            Tuple of (holdings_list, transactions_list)
        """
        holdings = []
        transactions = []
        
        try:
            # Determine CSV type based on columns
            columns = [col.lower().strip() for col in df.columns]
            
            # Holdings/AUM related columns
            holdings_keywords = ['folio', 'investor', 'aum', 'units', 'nav', 'value', 'scheme']
            
            # Transaction related columns  
            transaction_keywords = ['transaction', 'purchase', 'redeem', 'sip', 'stp', 'swp', 'amount', 'date']
            
            is_holdings = any(keyword in ' '.join(columns) for keyword in holdings_keywords)
            is_transactions = any(keyword in ' '.join(columns) for keyword in transaction_keywords)
            
            if is_holdings:
                # Process as holdings data
                for _, row in df.iterrows():
                    holding = {
                        'folio_number': self._safe_get(row, 'folio', 'folio_no', 'folio_number'),
                        'investor_name': self._safe_get(row, 'investor', 'investor_name', 'name'),
                        'scheme_name': self._safe_get(row, 'scheme', 'scheme_name', 'fund'),
                        'units': self._safe_convert(row, 'units', 'balance_units', 'no_of_units'),
                        'nav': self._safe_convert(row, 'nav', 'net_asset_value'),
                        'current_value': self._safe_convert(row, 'value', 'aum', 'current_value', 'market_value'),
                        'cost_value': self._safe_convert(row, 'cost', 'cost_value', 'purchase_value'),
                        'data_source': data_source,
                        'created_at': datetime.now().isoformat()
                    }
                    
                    # Remove None values and add to holdings
                    holding = {k: v for k, v in holding.items() if v is not None}
                    if holding.get('investor_name') and holding.get('scheme_name'):
                        holdings.append(holding)
            
            if is_transactions:
                # Process as transactions data
                for _, row in df.iterrows():
                    transaction = {
                        'folio_number': self._safe_get(row, 'folio', 'folio_no', 'folio_number'),
                        'investor_name': self._safe_get(row, 'investor', 'investor_name', 'name'),
                        'scheme_name': self._safe_get(row, 'scheme', 'scheme_name', 'fund'),
                        'transaction_type': self._safe_get(row, 'type', 'transaction_type', 'transaction'),
                        'transaction_date': self._safe_get(row, 'date', 'transaction_date', 'dt'),
                        'amount': self._safe_convert(row, 'amount', 'value', 'transaction_amount'),
                        'units': self._safe_convert(row, 'units', 'no_of_units'),
                        'nav': self._safe_convert(row, 'nav', 'net_asset_value'),
                        'data_source': data_source,
                        'created_at': datetime.now().isoformat()
                    }
                    
                    # Remove None values and add to transactions
                    transaction = {k: v for k, v in transaction.items() if v is not None}
                    if transaction.get('investor_name') and transaction.get('scheme_name'):
                        transactions.append(transaction)
            
            logger.info(f"Processed CSV: {len(holdings)} holdings, {len(transactions)} transactions")
            
        except Exception as e:
            logger.error(f"Error processing CSV DataFrame: {e}")
        
        return holdings, transactions
    
    def _safe_get(self, row, *possible_keys):
        """Safely get value from row using multiple possible column names"""
        for key in possible_keys:
            if key in row and pd.notna(row[key]) and str(row[key]).strip():
                return str(row[key]).strip()
        return None
    
    def _safe_convert(self, row, *possible_keys):
        """Safely convert numeric value from row using multiple possible column names"""
        for key in possible_keys:
            if key in row and pd.notna(row[key]):
                try:
                    # Remove commas and convert to float
                    value = str(row[key]).replace(',', '').replace('₹', '').replace('Rs.', '').strip()
                    return float(value) if value else None
                except (ValueError, TypeError):
                    continue
        return None
    
    def process_zip_file(self, zip_content: BytesIO, password: str = None, 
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
        
        # Use preset password if none provided
        if not password:
            preset_password = config.DATA_SOURCE_CONFIG.get(data_source, {}).get('zip_password', '')
            if preset_password:
                password = preset_password
                logger.info(f"Using preset password for {data_source}")
            else:
                logger.warning(f"No password provided for {data_source} and no preset found")
                result['metadata']['error'] = 'No password available'
                return result
        
        # Create temporary extract directory
        extract_dir = os.path.join(self.temp_dir, f'zip_extract_{id(zip_content)}')
        
        try:
            # Ensure clean directory
            if os.path.exists(extract_dir):
                shutil.rmtree(extract_dir)
            os.makedirs(extract_dir, exist_ok=True)
            
            # Extract ZIP
            logger.info(f"???? Extracting {data_source} ZIP file...")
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

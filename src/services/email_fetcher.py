"""
Email Fetcher Service - Connects to IMAP and fetches CAMS/KFintech mailback emails
Handles email deduplication and attachment extraction
"""

import imaplib
import email
from email.message import Message
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from io import BytesIO
from email.header import decode_header
from pathlib import Path
from dotenv import load_dotenv
import os

# Load environment
env_path = Path(__file__).parent.parent.parent / "Resources" / ".env"
load_dotenv(dotenv_path=env_path)

logger = logging.getLogger(__name__)


class EmailConfig:
    """Configuration for email connection"""
    
    # CAMS Configuration
    CAMS_CONFIG = {
        'sender': '@camsonline.com',
        'subjects': [
            'Mailback Report',
            'Portfolio Statement',
            'Holdings Report',
            'Transaction Report'
        ],
        'imap_host': 'imap.gmail.com',  # if user uses Gmail forwarding
        'imap_port': 993,
    }
    
    # KFintech Configuration
    KFINTECH_CONFIG = {
        'sender': '@kfintech.com',
        'subjects': [
            'eMail Report',
            'Portfolio Statement',
            'Holdings Report',
            'eKYC Mailback'
        ],
        'imap_host': 'imap.gmail.com',
        'imap_port': 993,
    }


class EmailFetcher:
    """
    Fetches and processes CAMS/KFintech mailback emails via IMAP
    
    Key Features:
    - Connects to IMAP email accounts
    - Searches for specific sender and subjects
    - Downloads password-protected ZIP attachments
    - Prevents duplicate processing via email_sync_log table
    - Returns list of email IDs and attachment bytes
    """
    
    def __init__(self, email_address: str, app_password: str, imap_host: str = 'imap.gmail.com', 
                 imap_port: int = 993, db_service=None):
        """
        Initialize email fetcher
        
        Args:
            email_address: Gmail/Outlook email address
            app_password: App password or IMAP password
            imap_host: IMAP server host (default: Gmail)
            imap_port: IMAP server port (default: 993 for SSL)
            db_service: SupabaseService instance for logging
        """
        self.email_address = email_address
        self.app_password = app_password
        self.imap_host = imap_host
        self.imap_port = imap_port
        self.db_service = db_service
        self.imap = None
        self.is_connected = False
    
    def connect(self) -> bool:
        """
        Establish IMAP connection
        
        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"🔗 Connecting to {self.imap_host}...")
            self.imap = imaplib.IMAP4_SSL(self.imap_host, self.imap_port)
            self.imap.login(self.email_address, self.app_password)
            self.is_connected = True
            logger.info(f"✓ Connected to IMAP server: {self.imap_host}")
            return True
        except imaplib.IMAP4.error as e:
            logger.error(f"✗ IMAP authentication failed: {e}")
            return False
        except Exception as e:
            logger.error(f"✗ Connection error: {e}")
            return False
    
    def disconnect(self):
        """Close IMAP connection"""
        if self.imap:
            try:
                self.imap.close()
                self.imap.logout()
                self.is_connected = False
                logger.info("✓ Disconnected from IMAP server")
            except Exception as e:
                logger.error(f"✗ Error disconnecting: {e}")
    
    def is_email_processed(self, email_uid: str) -> bool:
        """
        Check if email has already been processed (prevent duplicates)
        
        Args:
            email_uid: Unique email identifier
            
        Returns:
            True if already processed, False otherwise
        """
        if not self.db_service:
            return False
        
        try:
            return self.db_service.is_email_processed(email_uid)
        except Exception as e:
            logger.warning(f"⚠ Could not check email processing status: {e}")
            return False
    
    def search_emails_by_sender(self, sender_domain: str, days_back: int = 7) -> List[str]:
        """
        Search for emails from specific sender domain
        
        Args:
            sender_domain: Email domain (e.g., '@camsonline.com')
            days_back: Search emails from last N days
            
        Returns:
            List of email message IDs
        """
        if not self.is_connected:
            logger.error("✗ Not connected to IMAP server")
            return []
        
        try:
            # Select INBOX
            self.imap.select('INBOX')
            
            # Date filter
            date_filter = (datetime.now() - timedelta(days=days_back)).strftime("%d-%b-%Y")
            
            # Search criteria: From specific domain AND recent
            search_criteria = f'(FROM "{sender_domain}" SINCE {date_filter})'
            
            _, message_numbers = self.imap.search(None, search_criteria)
            message_ids = message_numbers[0].decode().split()
            
            logger.info(f"✓ Found {len(message_ids)} emails from {sender_domain}")
            return message_ids
        except Exception as e:
            logger.error(f"✗ Search error: {e}")
            return []
    
    def fetch_email(self, message_id: str) -> Optional[Message]:
        """
        Fetch complete email message
        
        Args:
            message_id: Email message ID from IMAP
            
        Returns:
            email.message.Message object or None if error
        """
        try:
            _, msg_data = self.imap.fetch(message_id, '(RFC822)')
            msg = email.message_from_bytes(msg_data[0][1])
            return msg
        except Exception as e:
            logger.error(f"✗ Error fetching email {message_id}: {e}")
            return None
    
    def extract_email_metadata(self, msg: Message) -> Dict[str, Any]:
        """
        Extract key metadata from email
        
        Args:
            msg: email.message.Message object
            
        Returns:
            Dictionary with email metadata
        """
        try:
            subject = decode_header(msg['Subject'])[0][0]
            if isinstance(subject, bytes):
                subject = subject.decode()
            
            sender = msg['From']
            received_date_str = msg['Date']
            
            # Parse received date
            from email.utils import parsedate_to_datetime
            try:
                received_date = parsedate_to_datetime(received_date_str)
            except:
                received_date = datetime.now()
            
            return {
                'subject': subject,
                'sender': sender,
                'received_date': received_date,
                'message_id': msg.get('Message-ID', ''),
            }
        except Exception as e:
            logger.error(f"✗ Error extracting metadata: {e}")
            return {}
    
    def extract_email_body(self, msg: Message) -> str:
        """
        Extract email body content (text and HTML)
        
        Args:
            msg: email.message.Message object
            
        Returns:
            Combined email body content as string
        """
        try:
            body = ""
            
            if msg.is_multipart():
                for part in msg.walk():
                    content_type = part.get_content_type()
                    content_disposition = str(part.get("Content-Disposition"))
                    
                    # Skip attachments, only get body content
                    if "attachment" not in content_disposition:
                        try:
                            payload = part.get_payload(decode=True)
                            if payload:
                                charset = part.get_content_charset() or 'utf-8'
                                content = payload.decode(charset, errors='ignore')
                                body += content + "\n"
                        except:
                            continue
            else:
                # Single part message
                try:
                    payload = msg.get_payload(decode=True)
                    if payload:
                        charset = msg.get_content_charset() or 'utf-8'
                        body = payload.decode(charset, errors='ignore')
                except:
                    body = str(msg.get_payload())
            
            return body.strip()
            
        except Exception as e:
            logger.error(f"Error extracting email body: {e}")
            return ""
    
    def extract_zip_attachments(self, msg: Message) -> List[Dict[str, Any]]:
        """
        Extract ZIP file attachments from email
        
        Args:
            msg: email.message.Message object
            
        Returns:
            List of dictionaries with attachment info:
            {
                'filename': str,
                'content': BytesIO,
                'size': int
            }
        """
        attachments = []
        
        try:
            for part in msg.walk():
                if part.get_content_disposition() == 'attachment':
                    filename = part.get_filename()
                    
                    # Only interested in ZIP files
                    if filename and filename.lower().endswith('.zip'):
                        payload = part.get_payload(decode=True)
                        
                        attachments.append({
                            'filename': filename,
                            'content': BytesIO(payload),
                            'size': len(payload)
                        })
                        
                        logger.info(f"✓ Extracted ZIP attachment: {filename} ({len(payload)} bytes)")
            
            if not attachments:
                logger.warning("⚠ No ZIP attachments found in email")
        except Exception as e:
            logger.error(f"✗ Error extracting attachments: {e}")
        
        return attachments
    
    def fetch_cams_emails(self, days_back: int = 7) -> List[Dict[str, Any]]:
        """
        Fetch CAMS mailback emails with attachments
        
        Args:
            days_back: Search emails from last N days
            
        Returns:
            List of email data with attachments
        """
        logger.info("\n📧 Fetching CAMS emails...")
        
        emails = []
        message_ids = self.search_emails_by_sender(EmailConfig.CAMS_CONFIG['sender'], days_back)
        
        for msg_id in message_ids:
            msg = self.fetch_email(msg_id)
            if not msg:
                continue
            
            metadata = self.extract_email_metadata(msg)
            
            # Check if already processed
            email_uid = f"{metadata.get('sender')}_{metadata.get('message_id')}"
            if self.is_email_processed(email_uid):
                logger.info(f"ℹ Email already processed: {metadata.get('subject')}")
                continue
            
            # Extract attachments
            attachments = self.extract_zip_attachments(msg)
            
            if attachments:
                emails.append({
                    'email_uid': email_uid,
                    'sender_email': metadata.get('sender'),
                    'subject': metadata.get('subject'),
                    'received_date': metadata.get('received_date'),
                    'data_source': 'CAMS',
                    'attachments': attachments,
                    'message_id': msg_id,
                })
        
        logger.info(f"✓ Total CAMS emails to process: {len(emails)}")
        return emails
    
    def fetch_kfintech_emails(self, days_back: int = 7) -> List[Dict[str, Any]]:
        """
        Fetch KFintech mailback emails with attachments
        
        Args:
            days_back: Search emails from last N days
            
        Returns:
            List of email data with attachments
        """
        logger.info("\n📧 Fetching KFintech emails...")
        
        emails = []
        message_ids = self.search_emails_by_sender(EmailConfig.KFINTECH_CONFIG['sender'], days_back)
        
        for msg_id in message_ids:
            msg = self.fetch_email(msg_id)
            if not msg:
                continue
            
            metadata = self.extract_email_metadata(msg)
            
            # Check if already processed
            email_uid = f"{metadata.get('sender')}_{metadata.get('message_id')}"
            if self.is_email_processed(email_uid):
                logger.info(f"ℹ Email already processed: {metadata.get('subject')}")
                continue
            
            # Extract attachments and email body
            attachments = self.extract_zip_attachments(msg)
            email_body = self.extract_email_body(msg)
            
            # For KFintech, we want emails with either attachments OR download links
            if attachments or email_body:
                emails.append({
                    'email_uid': email_uid,
                    'sender_email': metadata.get('sender'),
                    'subject': metadata.get('subject'),
                    'received_date': metadata.get('received_date'),
                    'data_source': 'KFintech',
                    'attachments': attachments,
                    'email_body': email_body,  # Add email body for link extraction
                    'message_id': msg_id,
                })
        
        logger.info(f"✓ Total KFintech emails to process: {len(emails)}")
        return emails
    
    def fetch_all_mailback_emails(self, days_back: int = 7) -> Dict[str, List[Dict[str, Any]]]:
        """
        Fetch all CAMS and KFintech mailback emails
        
        Args:
            days_back: Search emails from last N days
            
        Returns:
            Dictionary with 'cams' and 'kfintech' email lists
        """
        if not self.is_connected:
            logger.error("✗ Not connected to email server")
            return {'cams': [], 'kfintech': []}
        
        return {
            'cams': self.fetch_cams_emails(days_back),
            'kfintech': self.fetch_kfintech_emails(days_back),
        }


def get_email_fetcher(email_address: str = None, app_password: str = None, 
                      db_service = None) -> EmailFetcher:
    """
    Factory function to create EmailFetcher with credentials from environment
    
    Args:
        email_address: Override environment email
        app_password: Override environment password
        db_service: Database service for logging
        
    Returns:
        Initialized EmailFetcher instance
    """
    email_addr = email_address or os.getenv('IMAP_EMAIL')
    password = app_password or os.getenv('IMAP_PASSWORD')
    
    if not email_addr or not password:
        logger.error("✗ Email credentials not provided in arguments or environment")
        raise ValueError("IMAP_EMAIL and IMAP_PASSWORD required")
    
    fetcher = EmailFetcher(
        email_address=email_addr,
        app_password=password,
        db_service=db_service
    )
    
    return fetcher

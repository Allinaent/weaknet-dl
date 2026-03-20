import os
import time
import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type, before_sleep_log
import logging
from tqdm import tqdm

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class DownloadError(Exception):
    """Base exception class for download errors"""
    pass

class NetworkError(DownloadError):
    """Network-related download errors"""
    pass

class FileIOError(DownloadError):
    """File I/O related errors"""
    pass

class WeakNetDownloader:
    """A robust downloader for weak network environments using Tenacity."""
    
    def __init__(self, url, output_path, max_retries=10, timeout=30, chunk_size=1024*1024, resume=True):
        """
        Initialize the downloader.
        
        Args:
            url (str): The URL to download from
            output_path (str): Path where the file will be saved
            max_retries (int): Maximum number of retry attempts
            timeout (int): Timeout for each request in seconds
            chunk_size (int): Size of each download chunk in bytes
            resume (bool): Whether to resume interrupted downloads
        """
        self.url = url
        self.output_path = output_path
        self.max_retries = max_retries
        self.timeout = timeout
        self.chunk_size = chunk_size
        self.resume = resume
        self.temp_path = f"{output_path}.tmp"
        self.total_size = None
        self.downloaded_size = 0
        
    def _get_file_size(self):
        """Get the total size of the file from the server."""
        try:
            response = requests.head(self.url, allow_redirects=True, timeout=self.timeout)
            response.raise_for_status()
            size = response.headers.get('content-length')
            return int(size) if size else None
        except requests.RequestException as e:
            logger.warning(f"Failed to get file size: {e}")
            return None
    
    def _get_downloaded_size(self):
        """Get the size of the already downloaded file."""
        if os.path.exists(self.temp_path):
            return os.path.getsize(self.temp_path)
        return 0
    
    def _prepare_download(self):
        """Prepare for download by checking existing files and setting up headers."""
        self.total_size = self._get_file_size()
        self.downloaded_size = self._get_downloaded_size()
        
        if self.resume and self.downloaded_size > 0:
            if self.total_size and self.downloaded_size >= self.total_size:
                logger.info("Download already completed")
                return False
            logger.info(f"Resuming download from {self.downloaded_size} bytes")
        else:
            self.downloaded_size = 0
            try:
                if os.path.exists(self.temp_path):
                    os.remove(self.temp_path)
            except OSError as e:
                logger.warning(f"Failed to remove temp file: {e}")
        
        return True
    
    def _download_with_retry(self):
        """Download the file with retry logic."""
        headers = {}
        if self.resume and self.downloaded_size > 0:
            headers['Range'] = f'bytes={self.downloaded_size}-'
        
        @retry(
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(multiplier=1, min=2, max=30),
            retry=retry_if_exception_type((requests.RequestException, NetworkError)),
            before_sleep=before_sleep_log(logger, logging.WARNING)
        )
        def _download_chunk():
            try:
                response = requests.get(
                    self.url,
                    headers=headers,
                    stream=True,
                    timeout=self.timeout,
                    allow_redirects=True
                )
                response.raise_for_status()
                return response
            except requests.RequestException as e:
                raise NetworkError(f"Download failed: {e}")
        
        try:
            response = _download_chunk()
        except Exception as e:
            if hasattr(e, 'last_attempt') and hasattr(e.last_attempt, 'exception'):
                raise e.last_attempt.exception()
            raise
        
        mode = 'ab' if self.resume and self.downloaded_size > 0 else 'wb'
        
        with open(self.temp_path, mode) as f:
            with tqdm(
                total=self.total_size,
                initial=self.downloaded_size,
                unit='B',
                unit_scale=True,
                unit_divisor=1024,
                desc=os.path.basename(self.output_path)
            ) as pbar:
                for chunk in response.iter_content(chunk_size=self.chunk_size):
                    if chunk:
                        f.write(chunk)
                        pbar.update(len(chunk))
        
        os.rename(self.temp_path, self.output_path)
        logger.info(f"Download completed: {self.output_path}")
    
    def download(self):
        """Start the download process."""
        try:
            if not self._prepare_download():
                return True
            
            self._download_with_retry()
            return True
            
        except KeyboardInterrupt:
            logger.info("Download interrupted by user")
            raise
        except Exception as e:
            logger.error(f"Download failed: {e}")
            raise DownloadError(f"Failed to download file: {e}")

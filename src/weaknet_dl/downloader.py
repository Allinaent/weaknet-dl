"""Core downloader module with retry logic for unstable networks."""

import os
import sys
from typing import Optional, Callable
from pathlib import Path

import requests
from tqdm import tqdm
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    wait_random,
    retry_if_exception_type,
    before_sleep_log,
    RetryError,
)
import logging

logger = logging.getLogger(__name__)


class DownloadError(Exception):
    """Custom exception for download errors."""
    pass


class WeaknetDownloader:
    """
    A robust file downloader designed for unstable network conditions.
    
    Features:
    - Intelligent retry with exponential backoff
    - Resume partial downloads
    - Progress tracking
    - Configurable timeouts and retry policies
    """
    
    def __init__(
        self,
        max_retries: int = 5,
        chunk_size: int = 8192,
        timeout: int = 30,
        min_wait: int = 1,
        max_wait: int = 60,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ):
        """
        Initialize the downloader.
        
        Args:
            max_retries: Maximum number of retry attempts
            chunk_size: Size of download chunks in bytes
            timeout: Request timeout in seconds
            min_wait: Minimum wait time between retries (seconds)
            max_wait: Maximum wait time between retries (seconds)
            progress_callback: Optional callback for progress updates (downloaded, total)
        """
        self.max_retries = max_retries
        self.chunk_size = chunk_size
        self.timeout = timeout
        self.min_wait = min_wait
        self.max_wait = max_wait
        self.progress_callback = progress_callback
        
        # Create a session for connection pooling
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'weaknet-dl/0.1.0 (Robust Downloader)'
        })
    
    def _make_retry_decorator(self):
        """Create a retry decorator with configured parameters."""
        return retry(
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(multiplier=1, min=self.min_wait, max=self.max_wait) + wait_random(0, 2),
            retry=retry_if_exception_type((
                requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
                requests.exceptions.ChunkedEncodingError,
                requests.exceptions.RequestException,
            )),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True,
        )
    
    def _get_file_size(self, url: str) -> Optional[int]:
        """Get the file size from server headers."""
        try:
            response = self.session.head(url, timeout=self.timeout, allow_redirects=True)
            response.raise_for_status()
            return int(response.headers.get('Content-Length', 0)) or None
        except Exception:
            return None
    
    def _download_with_resume(
        self,
        url: str,
        output_path: Path,
        file_size: Optional[int],
        desc: Optional[str] = None,
    ) -> bool:
        """
        Download a file with resume support.
        
        Args:
            url: URL to download from
            output_path: Path to save the file
            file_size: Expected file size (optional)
            desc: Description for progress bar
            
        Returns:
            True if download was successful
        """
        # Check for partial download
        downloaded_size = output_path.stat().st_size if output_path.exists() else 0
        
        # If file is already complete, skip
        if file_size and downloaded_size >= file_size:
            logger.info(f"File already complete: {output_path}")
            return True
        
        headers = {}
        mode = 'wb'
        
        if downloaded_size > 0:
            # Resume from where we left off
            headers['Range'] = f'bytes={downloaded_size}-'
            mode = 'ab'
            logger.info(f"Resuming download from byte {downloaded_size}")
        
        @self._make_retry_decorator()
        def _do_download():
            response = self.session.get(
                url,
                headers=headers,
                timeout=self.timeout,
                stream=True,
            )
            response.raise_for_status()
            return response
        
        try:
            response = _do_download()
        except RetryError as e:
            raise DownloadError(f"Failed to download after {self.max_retries} attempts: {e}")
        
        # Determine total size
        if 'Content-Range' in response.headers:
            # Server supports range requests
            content_range = response.headers['Content-Range']
            total_size = int(content_range.split('/')[-1])
        elif file_size:
            total_size = file_size
        else:
            total_size = int(response.headers.get('Content-Length', 0)) or None
        
        # Setup progress bar
        initial = downloaded_size if mode == 'ab' else 0
        
        with open(output_path, mode) as f:
            with tqdm(
                total=total_size,
                initial=initial,
                unit='B',
                unit_scale=True,
                unit_divisor=1024,
                desc=desc or output_path.name,
                ncols=80,
            ) as pbar:
                try:
                    for chunk in response.iter_content(chunk_size=self.chunk_size):
                        if chunk:
                            f.write(chunk)
                            f.flush()
                            pbar.update(len(chunk))
                            
                            if self.progress_callback and total_size:
                                self.progress_callback(pbar.n, total_size)
                except (requests.exceptions.ConnectionError, 
                        requests.exceptions.Timeout,
                        requests.exceptions.ChunkedEncodingError) as e:
                    # Close the file and retry from current position
                    logger.warning(f"Connection interrupted: {e}")
                    raise DownloadError(f"Download interrupted: {e}")
        
        return True
    
    def download(
        self,
        url: str,
        output_path: Optional[str] = None,
        overwrite: bool = False,
    ) -> Path:
        """
        Download a file with robust retry logic.
        
        Args:
            url: URL to download
            output_path: Output file path (optional, auto-detected from URL)
            overwrite: Whether to overwrite existing files
            
        Returns:
            Path to the downloaded file
        """
        # Determine output path
        if output_path is None:
            # Extract filename from URL
            from urllib.parse import urlparse
            parsed = urlparse(url)
            filename = os.path.basename(parsed.path) or 'download'
            output_path = filename
        
        output_path = Path(output_path)
        
        # Check if file exists
        if output_path.exists() and not overwrite:
            file_size = self._get_file_size(url)
            existing_size = output_path.stat().st_size
            
            if file_size and existing_size >= file_size:
                logger.info(f"File already exists and is complete: {output_path}")
                return output_path
            else:
                logger.info(f"File exists but incomplete, will resume: {output_path}")
        
        # Ensure parent directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Get file size for progress tracking
        file_size = self._get_file_size(url)
        
        # Attempt download with retries
        max_attempts = 3  # Outer retry loop for resume
        for attempt in range(max_attempts):
            try:
                self._download_with_resume(
                    url,
                    output_path,
                    file_size,
                    desc=output_path.name,
                )
                break
            except DownloadError as e:
                if attempt < max_attempts - 1:
                    logger.warning(f"Download attempt {attempt + 1} failed, retrying...")
                    continue
                else:
                    raise
        
        # Verify download
        if file_size and output_path.exists():
            final_size = output_path.stat().st_size
            if final_size != file_size:
                logger.warning(
                    f"File size mismatch: expected {file_size}, got {final_size}"
                )
        
        logger.info(f"Download complete: {output_path}")
        return output_path
    
    def close(self):
        """Close the session."""
        self.session.close()
    
    def __enter__(self):
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
        return False

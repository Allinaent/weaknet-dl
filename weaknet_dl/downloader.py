"""
弱网下载器核心模块
实现基于Tenacity的智能重试下载策略
"""

import os
import time
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    stop_after_delay,
    wait_exponential,
    wait_random,
    before_sleep_log,
)
from tqdm import tqdm


@dataclass
class DownloadConfig:
    max_retries: int = 10
    max_time: int = 3600
    connect_timeout: int = 30
    read_timeout: int = 60
    chunk_size: int = 8192
    min_wait: float = 1.0
    max_wait: float = 30.0
    resume_enabled: bool = True
    verify_ssl: bool = True
    user_agent: str = "weaknet-dl/1.0.0"


class DownloadError(Exception):
    pass


class NetworkError(DownloadError):
    pass


class ServerError(DownloadError):
    pass


class RetryableError(NetworkError):
    pass


class FatalError(DownloadError):
    pass


def _is_retryable_status(status_code: int) -> bool:
    return status_code in (
        408,
        429,
        500,
        502,
        503,
        504,
    )


def _get_file_size(filepath: str) -> int:
    if os.path.exists(filepath):
        return os.path.getsize(filepath)
    return 0


def _create_retry_decorator(config: DownloadConfig):
    return retry(
        retry=retry_if_exception_type(RetryableError),
        stop=(stop_after_attempt(config.max_retries) | stop_after_delay(config.max_time)),
        wait=wait_exponential(multiplier=1, min=config.min_wait, max=config.max_wait) + wait_random(0, 2),
        reraise=True,
    )


class WeakNetDownloader:
    def __init__(self, config: Optional[DownloadConfig] = None):
        self.config = config or DownloadConfig()
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.config.user_agent})
        self._last_progress_time = 0
        self._progress_stall_threshold = 30
        self._last_downloaded = 0

    def _check_server_supports_resume(self, url: str) -> bool:
        try:
            response = self.session.head(
                url,
                timeout=self.config.connect_timeout,
                verify=self.config.verify_ssl,
                allow_redirects=True,
            )
            accept_ranges = response.headers.get("Accept-Ranges", "")
            return accept_ranges.lower() == "bytes"
        except Exception:
            return False

    def _get_remote_file_size(self, url: str) -> Optional[int]:
        try:
            response = self.session.head(
                url,
                timeout=self.config.connect_timeout,
                verify=self.config.verify_ssl,
                allow_redirects=True,
            )
            if response.status_code == 200:
                return int(response.headers.get("Content-Length", 0))
        except Exception:
            pass
        return None

    def _detect_stalled_download(self, current_downloaded: int) -> bool:
        current_time = time.time()
        if current_downloaded != self._last_downloaded:
            self._last_downloaded = current_downloaded
            self._last_progress_time = current_time
            return False
        
        if current_time - self._last_progress_time > self._progress_stall_threshold:
            return True
        return False

    @_create_retry_decorator(DownloadConfig())
    def _download_chunk(
        self,
        url: str,
        output_path: str,
        start_byte: int,
        end_byte: Optional[int] = None,
        progress_bar: Optional[tqdm] = None,
    ) -> int:
        headers = {}
        if start_byte > 0:
            if end_byte:
                headers["Range"] = f"bytes={start_byte}-{end_byte}"
            else:
                headers["Range"] = f"bytes={start_byte}-"

        try:
            response = self.session.get(
                url,
                headers=headers,
                stream=True,
                timeout=(self.config.connect_timeout, self.config.read_timeout),
                verify=self.config.verify_ssl,
                allow_redirects=True,
            )

            if response.status_code == 416:
                return 0

            if _is_retryable_status(response.status_code):
                raise RetryableError(f"Server returned retryable status: {response.status_code}")

            if response.status_code not in (200, 206):
                raise ServerError(f"Server returned error status: {response.status_code}")

            mode = "ab" if start_byte > 0 else "wb"
            downloaded = start_byte

            with open(output_path, mode) as f:
                for chunk in response.iter_content(chunk_size=self.config.chunk_size):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        if progress_bar:
                            progress_bar.update(len(chunk))

                        if self._detect_stalled_download(downloaded):
                            raise RetryableError("Download stalled, retrying...")

            return downloaded

        except requests.exceptions.Timeout as e:
            raise RetryableError(f"Request timeout: {e}")
        except requests.exceptions.ConnectionError as e:
            raise RetryableError(f"Connection error: {e}")
        except requests.exceptions.ChunkedEncodingError as e:
            raise RetryableError(f"Chunked encoding error: {e}")
        except RetryableError:
            raise
        except ServerError:
            raise
        except Exception as e:
            if isinstance(e, RetryableError):
                raise
            raise RetryableError(f"Unexpected error: {e}")

    def download(
        self,
        url: str,
        output_path: str,
        show_progress: bool = True,
    ) -> str:
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            raise FatalError(f"Invalid URL: {url}")

        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)

        supports_resume = self.config.resume_enabled and self._check_server_supports_resume(url)
        remote_size = self._get_remote_file_size(url)
        existing_size = _get_file_size(output_path)

        if existing_size > 0 and supports_resume:
            if remote_size and existing_size >= remote_size:
                return output_path
            start_byte = existing_size
        else:
            start_byte = 0
            if os.path.exists(output_path):
                os.remove(output_path)

        progress_bar = None
        if show_progress:
            total_size = remote_size if remote_size else None
            initial = start_byte if start_byte > 0 else 0
            progress_bar = tqdm(
                total=total_size,
                initial=initial,
                unit="B",
                unit_scale=True,
                unit_divisor=1024,
                desc=os.path.basename(output_path),
                ascii=False,
            )

        self._last_progress_time = time.time()
        self._last_downloaded = start_byte

        retry_decorator = _create_retry_decorator(self.config)
        decorated_download = retry_decorator(self._download_chunk)

        try:
            downloaded = decorated_download(
                url=url,
                output_path=output_path,
                start_byte=start_byte,
                progress_bar=progress_bar,
            )

            if progress_bar:
                progress_bar.close()

            return output_path

        except Exception as e:
            if progress_bar:
                progress_bar.close()
            raise DownloadError(f"Download failed after all retries: {e}")

    def close(self):
        self.session.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False

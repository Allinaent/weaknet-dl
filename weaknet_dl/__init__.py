"""
weaknet-dl: 弱网环境下的稳定下载工具
"""

from .downloader import (
    DownloadConfig,
    WeakNetDownloader,
    DownloadError,
    NetworkError,
    ServerError,
    RetryableError,
    FatalError,
)
from .cli import main

__version__ = "1.0.0"
__all__ = [
    "DownloadConfig",
    "WeakNetDownloader",
    "DownloadError",
    "NetworkError",
    "ServerError",
    "RetryableError",
    "FatalError",
    "main",
]

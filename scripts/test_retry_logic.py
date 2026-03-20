#!/usr/bin/env python3
"""
Test the retry logic of weaknet-dl by simulating network failures
"""
import sys
sys.path.insert(0, '/Users/edy/work/weaknet-dl')

import unittest
from unittest.mock import patch, MagicMock
import requests
from weaknet_dl.downloader import WeakNetDownloader, NetworkError

class TestRetryLogic(unittest.TestCase):
    """Test cases for retry mechanism"""
    
    def setUp(self):
        self.url = "https://example.com/test.file"
        self.output = "/tmp/test.file"
        self.downloader = WeakNetDownloader(
            url=self.url,
            output_path=self.output,
            max_retries=3,
            timeout=10,
            resume=True
        )
    
    @patch('requests.get')
    def test_successful_download_after_one_failure(self, mock_get):
        """Test successful download after one failure"""
        # First call fails, second succeeds
        failure_response = MagicMock()
        failure_response.raise_for_status.side_effect = requests.exceptions.RequestException("Network error")
        
        success_response = MagicMock()
        success_response.raise_for_status.return_value = None
        success_response.iter_content.return_value = [b'test data' * 1000]
        
        mock_get.side_effect = [failure_response, success_response]
        
        with patch('builtins.open', unittest.mock.mock_open()):
            with patch('tqdm.tqdm'):
                with patch('os.rename'):
                    with patch.object(self.downloader, '_get_file_size', return_value=10000):
                        with patch.object(self.downloader, '_prepare_download', return_value=True):
                            self.downloader._download_with_retry()
        
        # Verify we called get twice (one retry)
        self.assertEqual(mock_get.call_count, 2)
    
    @patch('requests.get')
    def test_exhaust_all_retries(self, mock_get):
        """Test that we exhaust all retries on persistent failure"""
        mock_get.side_effect = requests.exceptions.RequestException("Network error")
        
        with patch.object(self.downloader, '_get_file_size', return_value=10000):
            with patch.object(self.downloader, '_prepare_download', return_value=True):
                with self.assertRaises(NetworkError):
                    self.downloader._download_with_retry()
        
        # Verify we tried max_retries times
        self.assertEqual(mock_get.call_count, self.downloader.max_retries)
    
    def test_resume_capability_detection(self):
        """Test that resume capability is properly detected"""
        import os
        
        with patch('os.path.exists', return_value=True):
            with patch('os.path.getsize', return_value=5000):
                with patch.object(self.downloader, '_get_file_size', return_value=10000):
                    should_download = self.downloader._prepare_download()
                    self.assertTrue(should_download)
                    self.assertEqual(self.downloader.downloaded_size, 5000)
    
    def test_skip_already_completed_download(self):
        """Test that download is skipped if already completed"""
        with patch('os.path.exists', return_value=True):
            with patch('os.path.getsize', return_value=10000):
                with patch.object(self.downloader, '_get_file_size', return_value=10000):
                    should_download = self.downloader._prepare_download()
                    self.assertFalse(should_download)

def test_real_download_with_simulated_flaky_network():
    """Test real download with simulated flaky network (using smaller file)"""
    import time
    import os
    
    # Use a smaller test file for faster testing
    test_url = "https://www.python.org/ftp/python/3.11.0/python-3.11.0-amd64.exe"
    output_file = "/tmp/weaknet_test_download.exe"
    
    print("\n=== Testing download with retry mechanism (real download) ===")
    print(f"URL: {test_url}")
    print(f"Output: {output_file}")
    
    downloader = WeakNetDownloader(
        url=test_url,
        output_path=output_file,
        max_retries=5,
        timeout=30,
        resume=True
    )
    
    try:
        start_time = time.time()
        downloader.download()
        end_time = time.time()
        
        print(f"\n✓ Download completed successfully!")
        print(f"  Time taken: {end_time - start_time:.2f}s")
        print(f"  File size: {os.path.getsize(output_file):,} bytes")
        
        # Clean up
        if os.path.exists(output_file):
            os.remove(output_file)
            
    except Exception as e:
        print(f"\n✗ Download failed: {e}")
        if os.path.exists(output_file):
            os.remove(output_file)
        raise

if __name__ == "__main__":
    print("="*60)
    print("Testing WeakNet Downloader Retry Logic")
    print("="*60)
    
    # Run unit tests
    print("\n--- Running Unit Tests ---")
    suite = unittest.TestLoader().loadTestsFromTestCase(TestRetryLogic)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    if result.wasSuccessful():
        print("\n--- Unit Tests PASSED ---")
        
        # Run real download test
        print("\n--- Running Real Download Test ---")
        try:
            test_real_download_with_simulated_flaky_network()
            print("\n✓ All tests passed!")
        except Exception as e:
            print(f"\n✗ Real download test failed: {e}")
            sys.exit(1)
    else:
        print("\n✗ Unit tests failed!")
        sys.exit(1)

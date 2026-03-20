#!/usr/bin/env python3
"""
Test resume functionality by simulating download interruption
"""
import sys
sys.path.insert(0, '/Users/edy/work/weaknet-dl')

import os
import time
import threading
from weaknet_dl.downloader import WeakNetDownloader

class InterruptableDownloader(WeakNetDownloader):
    """Extended downloader that can be interrupted mid-download"""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.interrupt_after = None
        self.chunks_received = 0
        self._interrupted = False
        
    def set_interrupt_after(self, chunks):
        """Interrupt after receiving N chunks"""
        self.interrupt_after = chunks
        self._interrupted = False
        
    def _download_with_retry(self):
        """Override to add interruption capability"""
        headers = {}
        if self.resume and self.downloaded_size > 0:
            headers['Range'] = f'bytes={self.downloaded_size}-'
        
        from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type, before_sleep_log
        import logging
        import requests
        from tqdm import tqdm
        
        logger = logging.getLogger(__name__)
        
        @retry(
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(multiplier=1, min=2, max=30),
            retry=retry_if_exception_type((requests.RequestException, Exception)),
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
                raise Exception(f"Download failed: {e}")
        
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
                        self.chunks_received += 1
                        
                        # Check if we should interrupt
                        if self.interrupt_after and self.chunks_received >= self.interrupt_after and not self._interrupted:
                            self._interrupted = True
                            print(f"\n*** SIMULATING NETWORK INTERRUPTION AFTER {self.chunks_received} CHUNKS ***")
                            raise Exception("Simulated network failure")
        
        if not self._interrupted:
            os.rename(self.temp_path, self.output_path)
            logger.info(f"Download completed: {self.output_path}")

def test_resume():
    """Test resume functionality"""
    test_url = "https://www.python.org/ftp/python/3.11.0/python-3.11.0-amd64.exe"
    output_file = "/tmp/test_resume_download.exe"
    
    # Clean up any previous test files
    for f in [output_file, f"{output_file}.tmp"]:
        if os.path.exists(f):
            os.remove(f)
    
    print("="*60)
    print("TEST 1: Start download and simulate interruption")
    print("="*60)
    
    downloader = InterruptableDownloader(
        url=test_url,
        output_path=output_file,
        max_retries=1,  # Only one retry attempt so we can interrupt
        timeout=30,
        resume=True
    )
    
    # Interrupt after 5 chunks (about 5MB)
    downloader.set_interrupt_after(5)
    
    try:
        downloader.download()
    except Exception as e:
        print(f"Download interrupted as expected: {e}")
    
    # Check if temp file exists
    temp_file = f"{output_file}.tmp"
    if os.path.exists(temp_file):
        partial_size = os.path.getsize(temp_file)
        print(f"\nPartial download file exists: {temp_file}")
        print(f"Partial size: {partial_size:,} bytes")
    else:
        print("\nERROR: No partial download file found!")
        return False
    
    print("\n" + "="*60)
    print("TEST 2: Resume download from partial file")
    print("="*60)
    
    # Create a new downloader to resume
    downloader2 = WeakNetDownloader(
        url=test_url,
        output_path=output_file,
        max_retries=5,
        timeout=30,
        resume=True
    )
    
    start_time = time.time()
    try:
        downloader2.download()
        end_time = time.time()
        
        if os.path.exists(output_file):
            final_size = os.path.getsize(output_file)
            print(f"\n✓ Download completed successfully!")
            print(f"  Final file size: {final_size:,} bytes")
            print(f"  Time taken for resume: {end_time - start_time:.2f}s")
            
            # Clean up
            os.remove(output_file)
            return True
        else:
            print("\n✗ Download completed but file not found!")
            return False
            
    except Exception as e:
        print(f"\n✗ Resume failed: {e}")
        # Clean up
        for f in [output_file, temp_file]:
            if os.path.exists(f):
                os.remove(f)
        return False

def main():
    print("Testing WeakNet Downloader Resume Capability")
    print("="*60)
    
    success = test_resume()
    
    print("\n" + "="*60)
    if success:
        print("✓ ALL TESTS PASSED - Resume functionality works correctly!")
    else:
        print("✗ TESTS FAILED - Resume functionality has issues!")
    print("="*60)
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())

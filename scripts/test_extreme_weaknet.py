#!/usr/bin/env python3
"""
Test weaknet-dl under EXTREME weak network conditions using application-level simulation
This test simulates very poor network with high packet loss and bandwidth limits.
"""
import sys
sys.path.insert(0, '/Users/edy/work/weaknet-dl')

import os
import time
from unittest.mock import patch
import requests

# Import the flaky network handler
sys.path.insert(0, '/Users/edy/work/weaknet-dl/scripts')
from flaky_network_handler import create_flaky_session, NETWORK_CONDITIONS, print_network_conditions

def test_download_with_flaky_network(condition_name, url, output_file):
    """Test download under specified network conditions"""
    
    condition = NETWORK_CONDITIONS[condition_name]
    print(f"\n{'='*60}")
    print(f"TESTING UNDER NETWORK CONDITION: {condition_name.upper()}")
    print(f"Description: {condition['description']}")
    print('='*60)
    
    # Create flaky session with the specified conditions
    flaky_session = create_flaky_session(**{
        k: v for k, v in condition.items() if k != 'description'
    })
    
    # Clean up previous test files
    for f in [output_file, f"{output_file}.tmp"]:
        if os.path.exists(f):
            os.remove(f)
    
    # Patch requests.get to use our flaky session
    original_get = requests.get
    
    def flaky_get(*args, **kwargs):
        # Use our flaky session for GET requests
        return flaky_session.get(*args, **kwargs)
    
    # Also patch head requests
    original_head = requests.head
    
    def flaky_head(*args, **kwargs):
        # Simulate flaky behavior for HEAD too
        if hasattr(flaky_session.adapters['https://'], 'packet_loss_rate'):
            loss_rate = flaky_session.adapters['https://'].packet_loss_rate
            if __import__('random').random() < loss_rate:
                print("[FlakyNetwork] Simulating packet loss for HEAD request")
                raise requests.exceptions.ConnectionError("Simulated HEAD failure")
        return flaky_session.head(*args, **kwargs)
    
    start_time = time.time()
    
    try:
        with patch('requests.get', side_effect=flaky_get):
            with patch('requests.head', side_effect=flaky_head):
                # Now import and use the downloader
                from weaknet_dl.downloader import WeakNetDownloader, DownloadError
                
                downloader = WeakNetDownloader(
                    url=url,
                    output_path=output_file,
                    max_retries=20,  # More retries for worse conditions
                    timeout=60,
                    resume=True
                )
                
                downloader.download()
        
        end_time = time.time()
        
        if os.path.exists(output_file):
            file_size = os.path.getsize(output_file)
            print(f"\n{'='*60}")
            print(f"✓ DOWNLOAD COMPLETED under {condition_name}!")
            print(f"  File size: {file_size:,} bytes")
            print(f"  Total time: {end_time - start_time:.2f}s")
            print(f"  Average speed: {file_size / (end_time - start_time) / 1024:.2f} KB/s")
            print('='*60)
            
            # Clean up
            os.remove(output_file)
            return True
        else:
            print(f"\n✗ Download completed but file not found!")
            return False
            
    except DownloadError as e:
        end_time = time.time()
        print(f"\n✗ DOWNLOAD FAILED after {end_time - start_time:.2f}s")
        print(f"  Error: {e}")
        
        # Clean up partial files
        for f in [output_file, f"{output_file}.tmp"]:
            if os.path.exists(f):
                os.remove(f)
        return False
    except Exception as e:
        end_time = time.time()
        print(f"\n✗ UNEXPECTED ERROR after {end_time - start_time:.2f}s")
        print(f"  Error: {e}")
        import traceback
        traceback.print_exc()
        
        # Clean up
        for f in [output_file, f"{output_file}.tmp"]:
            if os.path.exists(f):
                os.remove(f)
        return False

def main():
    # Smaller test file for faster testing under bad conditions
    # Using Python Windows installer (~25MB)
    TEST_URL = "https://www.python.org/ftp/python/3.11.0/python-3.11.0.exe"  # ~25MB
    OUTPUT_FILE = "/tmp/weaknet_extreme_test.exe"
    
    print_network_conditions()
    
    # Test sequence - progressively worse conditions
    test_conditions = ['weak', 'poor', 'terrible']
    
    results = {}
    
    for condition in test_conditions:
        success = test_download_with_flaky_network(condition, TEST_URL, OUTPUT_FILE)
        results[condition] = success
        
        # Pause between tests
        if condition != test_conditions[-1]:
            print("\nPausing 5 seconds before next test...")
            time.sleep(5)
    
    # Summary
    print(f"\n\n{'='*60}")
    print("TEST SUMMARY")
    print('='*60)
    for condition, success in results.items():
        status = "PASSED" if success else "FAILED"
        desc = NETWORK_CONDITIONS[condition]['description']
        print(f"  {condition}: {status} - {desc}")
    
    print('='*60)
    passed = sum(results.values())
    total = len(results)
    print(f"Result: {passed}/{total} tests passed")
    
    if passed == total:
        print("✓ Excellent! weaknet-dl handles all weak network conditions!")
    else:
        print("⚠ Some conditions failed - consider increasing retry count or timeout")
    print('='*60)

if __name__ == "__main__":
    main()

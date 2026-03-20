#!/usr/bin/env python3
"""
Test script for weaknet-dl downloader under various network conditions
"""
import subprocess
import time
import os
import json
import argparse
from datetime import datetime

TEST_URL = "https://www.python.org/ftp/python/3.11.0/python-3.11.0-amd64.exe"
TEST_OUTPUT_DIR = "/Users/edy/work/weaknet-dl/test_results"
WEAKNET_SCRIPT = "/Users/edy/work/weaknet-dl/scripts/weaknet_simulator.sh"

def run_command(cmd, shell=True, capture_output=True, text=True):
    """Run a command and return the result"""
    try:
        result = subprocess.run(
            cmd,
            shell=shell,
            capture_output=capture_output,
            text=text,
            timeout=300
        )
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "Command timed out"

def get_network_status():
    """Get current network simulation status"""
    return run_command(f"sudo {WEAKNET_SCRIPT} status")

def start_weaknet(profile):
    """Start weak network simulation"""
    return run_command(f"sudo {WEAKNET_SCRIPT} start {profile}")

def stop_weaknet():
    """Stop weak network simulation"""
    return run_command(f"sudo {WEAKNET_SCRIPT} stop")

def test_download(profile_name, url, output_file, retries=5, timeout=60):
    """Test download with current network conditions"""
    start_time = time.time()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = os.path.join(TEST_OUTPUT_DIR, f"test_{profile_name}_{timestamp}.log")
    
    cmd = (
        f"source /Users/edy/work/weaknet-dl/venv/bin/activate && "
        f"weaknet-dl -u {url} -o {output_file} -r {retries} -t {timeout} 2>&1 | tee {log_file}"
    )
    
    print(f"\n=== Testing download under {profile_name} network ===")
    print(f"Command: {cmd}")
    
    returncode, stdout, stderr = run_command(cmd)
    
    end_time = time.time()
    duration = end_time - start_time
    
    # Check if file exists and get size
    file_size = os.path.getsize(output_file) if os.path.exists(output_file) else 0
    
    result = {
        "profile": profile_name,
        "timestamp": timestamp,
        "success": returncode == 0,
        "returncode": returncode,
        "duration": round(duration, 2),
        "file_size": file_size,
        "stdout": stdout[:5000],  # Truncate long output
        "stderr": stderr[:5000],
        "log_file": log_file
    }
    
    # Clean up
    if os.path.exists(output_file):
        os.remove(output_file)
    if os.path.exists(f"{output_file}.tmp"):
        os.remove(f"{output_file}.tmp")
    
    return result

def print_result_summary(results):
    """Print summary of test results"""
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    
    for result in results:
        status = "PASS" if result["success"] else "FAIL"
        print(f"\n{result['profile']}: {status}")
        print(f"  Duration: {result['duration']}s")
        print(f"  File Size: {result['file_size']:,} bytes")
        if not result["success"]:
            print(f"  Error: {result['stderr'][:200]}")
    
    # Summary statistics
    passed = sum(1 for r in results if r["success"])
    total = len(results)
    print(f"\n{'='*60}")
    print(f"Results: {passed}/{total} tests passed")
    print("="*60)
    
    # Save results to JSON
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    result_file = os.path.join(TEST_OUTPUT_DIR, f"test_results_{timestamp}.json")
    with open(result_file, 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nFull results saved to: {result_file}")

def main():
    parser = argparse.ArgumentParser(description="Test weaknet-dl under various network conditions")
    parser.add_argument("--url", default=TEST_URL, help="URL to download for testing")
    parser.add_argument("--profiles", nargs="+", default=["normal", "weak", "very_weak", "high_latency", "packet_loss"],
                        help="Network profiles to test")
    parser.add_argument("--retries", type=int, default=10, help="Maximum retries")
    parser.add_argument("--timeout", type=int, default=45, help="Timeout per request")
    
    args = parser.parse_args()
    
    # Ensure output directory exists
    os.makedirs(TEST_OUTPUT_DIR, exist_ok=True)
    
    results = []
    output_file = os.path.join(TEST_OUTPUT_DIR, "test_download.bin")
    
    try:
        for profile in args.profiles:
            print(f"\n{'='*60}")
            print(f"Testing profile: {profile}")
            print("="*60)
            
            # Stop any existing simulation first
            stop_weaknet()
            time.sleep(2)
            
            # Start weak network simulation if not normal
            if profile != "normal":
                code, out, err = start_weaknet(profile)
                if code != 0:
                    print(f"Failed to start {profile} simulation: {err}")
                    continue
                time.sleep(3)  # Wait for network to stabilize
            
            # Show status
            get_network_status()
            
            # Run download test
            result = test_download(profile, args.url, output_file, args.retries, args.timeout)
            results.append(result)
            
            print(f"\nResult for {profile}: {'SUCCESS' if result['success'] else 'FAILED'}")
            print(f"Duration: {result['duration']}s")
            
            # Stop simulation
            if profile != "normal":
                stop_weaknet()
                time.sleep(2)
            
            # Pause between tests
            time.sleep(3)
    
    finally:
        # Ensure network is restored
        stop_weaknet()
        print("\nNetwork restored to normal")
        
        # Print summary
        if results:
            print_result_summary(results)

if __name__ == "__main__":
    main()

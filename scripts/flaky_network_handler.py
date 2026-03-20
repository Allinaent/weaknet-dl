#!/usr/bin/env python3
"""
Flaky Network Handler - A wrapper around requests to simulate poor network conditions
This module allows testing download behavior under extreme weak network conditions
without requiring system-level network modifications.
"""
import time
import random
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

class FlakyNetworkAdapter(HTTPAdapter):
    """
    A custom HTTP adapter that simulates poor network conditions:
    - Random packet loss (throws exceptions)
    - Artificial delay
    - Bandwidth throttling by chunked response simulation
    """
    
    def __init__(self, packet_loss_rate=0.3, min_delay=0.5, max_delay=2.0, bandwidth_limit=None, *args, **kwargs):
        """
        Initialize flaky network adapter
        
        Args:
            packet_loss_rate: Probability of request failure (0.0 - 1.0)
            min_delay: Minimum artificial delay in seconds
            max_delay: Maximum artificial delay in seconds
            bandwidth_limit: Limit bandwidth in bytes per second (None for no limit)
        """
        self.packet_loss_rate = packet_loss_rate
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.bandwidth_limit = bandwidth_limit
        super().__init__(*args, **kwargs)
    
    def send(self, request, stream=False, timeout=None, verify=True, cert=None, proxies=None):
        """Override send to add network simulation"""
        
        # Simulate random packet loss before sending
        if random.random() < self.packet_loss_rate:
            print(f"[FlakyNetwork] Simulating packet loss - request failed")
            raise requests.exceptions.ConnectionError(
                "Simulated network connection failure (flaky network test)"
            )
        
        # Simulate network latency
        delay = random.uniform(self.min_delay, self.max_delay)
        print(f"[FlakyNetwork] Simulating network delay: {delay:.2f}s")
        time.sleep(delay)
        
        # Proceed with actual request
        response = super().send(
            request, stream=stream, timeout=timeout, 
            verify=verify, cert=cert, proxies=proxies
        )
        
        # If bandwidth limit is set and we're streaming, wrap the response
        if stream and self.bandwidth_limit and response.status_code == 200:
            response.raw = self.throttle_response(response.raw)
        
        return response
    
    def throttle_response(self, raw_response):
        """Wrap the response to simulate bandwidth throttling"""
        original_read = raw_response.read
        
        def throttled_read(amt=None, decode_content=None):
            data = original_read(amt, decode_content)
            if data and self.bandwidth_limit:
                # Calculate delay based on bandwidth limit
                delay = len(data) / self.bandwidth_limit
                print(f"[FlakyNetwork] Throttling: {len(data)} bytes, adding {delay:.2f}s delay")
                time.sleep(delay)
            return data
        
        raw_response.read = throttled_read
        return raw_response

def create_flaky_session(packet_loss_rate=0.3, min_delay=0.5, max_delay=2.0, bandwidth_limit=None):
    """Create a requests session with flaky network simulation"""
    session = requests.Session()
    
    # Create and mount the flaky adapter
    adapter = FlakyNetworkAdapter(
        packet_loss_rate=packet_loss_rate,
        min_delay=min_delay,
        max_delay=max_delay,
        bandwidth_limit=bandwidth_limit
    )
    
    # Mount for both http and https
    session.mount('http://', adapter)
    session.mount('https://', adapter)
    
    return session

# Network condition presets
NETWORK_CONDITIONS = {
    'normal': {
        'packet_loss_rate': 0.0,
        'min_delay': 0.01,
        'max_delay': 0.05,
        'bandwidth_limit': None,
        'description': 'Normal network - no simulation'
    },
    'weak': {
        'packet_loss_rate': 0.1,
        'min_delay': 0.2,
        'max_delay': 0.8,
        'bandwidth_limit': 500 * 1024,  # 500 KB/s
        'description': 'Weak network - 500KB/s, 10% packet loss'
    },
    'poor': {
        'packet_loss_rate': 0.25,
        'min_delay': 0.5,
        'max_delay': 2.0,
        'bandwidth_limit': 100 * 1024,  # 100 KB/s
        'description': 'Poor network - 100KB/s, 25% packet loss'
    },
    'terrible': {
        'packet_loss_rate': 0.4,
        'min_delay': 1.0,
        'max_delay': 4.0,
        'bandwidth_limit': 30 * 1024,  # 30 KB/s
        'description': 'Terrible network - 30KB/s, 40% packet loss'
    },
    'nightmare': {
        'packet_loss_rate': 0.6,
        'min_delay': 2.0,
        'max_delay': 6.0,
        'bandwidth_limit': 10 * 1024,  # 10 KB/s
        'description': 'Nightmare network - 10KB/s, 60% packet loss'
    }
}

def print_network_conditions():
    """Print available network conditions"""
    print("\nAvailable Network Conditions:")
    for name, params in NETWORK_CONDITIONS.items():
        print(f"  {name}: {params['description']}")

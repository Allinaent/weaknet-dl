"""
下载速度限制器 - 通过代理方式模拟弱网环境
可以作为中间层限制下载速度和模拟丢包
"""

import time
import random
from typing import Optional, Iterator


class SpeedLimiter:
    """
    下载速度限制器
    
    模拟弱网环境：
    - 带宽限制
    - 随机延迟
    - 丢包模拟
    """
    
    def __init__(
        self,
        max_speed_kbps: float = 10.0,  # 默认 10KB/s (非常慢)
        latency_ms: float = 500.0,      # 默认 500ms 延迟
        packet_loss_rate: float = 0.20, # 默认 20% 丢包
        jitter_ms: float = 300.0,       # 抖动范围
    ):
        """
        初始化速度限制器
        
        Args:
            max_speed_kbps: 最大下载速度 (KB/s)
            latency_ms: 基础延迟 (ms)
            packet_loss_rate: 丢包率 (0.0-1.0)
            jitter_ms: 延迟抖动 (ms)
        """
        self.max_speed_bps = max_speed_kbps * 1024  # 转换为 bytes/s
        self.latency_ms = latency_ms
        self.packet_loss_rate = packet_loss_rate
        self.jitter_ms = jitter_ms
        
        self._last_chunk_time = 0
        self._bytes_sent_in_window = 0
        self._window_start_time = time.time()
        
    def _should_drop_packet(self) -> bool:
        """模拟丢包"""
        return random.random() < self.packet_loss_rate
    
    def _get_delay(self) -> float:
        """获取当前延迟（包含抖动）"""
        jitter = random.uniform(-self.jitter_ms, self.jitter_ms)
        return max(0, (self.latency_ms + jitter) / 1000.0)  # 转换为秒
    
    def _throttle(self, chunk_size: int):
        """
        根据带宽限制计算需要等待的时间
        
        Args:
            chunk_size: 当前数据块大小 (bytes)
        """
        now = time.time()
        
        # 计算发送当前块所需的最短时间
        min_time_needed = chunk_size / self.max_speed_bps
        
        # 计算实际经过的时间
        if self._last_chunk_time > 0:
            elapsed = now - self._last_chunk_time
            
            # 如果发送太快，需要等待
            if elapsed < min_time_needed:
                sleep_time = min_time_needed - elapsed
                time.sleep(sleep_time)
        
        self._last_chunk_time = time.time()
    
    def limit_stream(
        self,
        data_iterator: Iterator[bytes],
        chunk_size: int = 1024,
    ) -> Iterator[bytes]:
        """
        对数据流进行限速处理
        
        Args:
            data_iterator: 原始数据迭代器
            chunk_size: 分块大小
            
        Yields:
            限速后的数据块
        """
        for chunk in data_iterator:
            # 模拟丢包 - 随机跳过某些块
            if self._should_drop_packet():
                # 模拟连接中断，抛出异常
                raise ConnectionError(f"模拟丢包: 丢包率 {self.packet_loss_rate*100:.0f}%")
            
            # 应用延迟
            delay = self._get_delay()
            if delay > 0:
                time.sleep(delay)
            
            # 应用带宽限制
            self._throttle(len(chunk))
            
            yield chunk
    
    def limit_data(self, data: bytes, chunk_size: int = 1024) -> Iterator[bytes]:
        """
        对完整数据进行限速分块
        
        Args:
            data: 完整数据
            chunk_size: 分块大小
            
        Yields:
            限速后的数据块
        """
        for i in range(0, len(data), chunk_size):
            chunk = data[i:i + chunk_size]
            
            # 模拟丢包
            if self._should_drop_packet():
                raise ConnectionError(f"模拟丢包: 丢包率 {self.packet_loss_rate*100:.0f}%")
            
            # 应用延迟
            time.sleep(self._get_delay())
            
            # 应用带宽限制
            self._throttle(len(chunk))
            
            yield chunk


class WeakNetworkSimulator:
    """
    弱网环境模拟器
    
    提供多种预设的弱网场景
    """
    
    @staticmethod
    def extreme_slow() -> SpeedLimiter:
        """
        极慢网络（2G边缘信号）
        - 速度: 5 KB/s
        - 延迟: 800ms
        - 丢包: 30%
        """
        return SpeedLimiter(
            max_speed_kbps=5.0,
            latency_ms=800.0,
            packet_loss_rate=0.30,
            jitter_ms=500.0
        )
    
    @staticmethod
    def very_slow() -> SpeedLimiter:
        """
        非常慢的网络（2G）
        - 速度: 10 KB/s
        - 延迟: 600ms
        - 丢包: 20%
        """
        return SpeedLimiter(
            max_speed_kbps=10.0,
            latency_ms=600.0,
            packet_loss_rate=0.20,
            jitter_ms=400.0
        )
    
    @staticmethod
    def slow() -> SpeedLimiter:
        """
        慢速网络（3G差信号）
        - 速度: 30 KB/s
        - 延迟: 400ms
        - 丢包: 10%
        """
        return SpeedLimiter(
            max_speed_kbps=30.0,
            latency_ms=400.0,
            packet_loss_rate=0.10,
            jitter_ms=200.0
        )
    
    @staticmethod
    def unstable() -> SpeedLimiter:
        """
        不稳定网络（WiFi信号差）
        - 速度: 50 KB/s
        - 延迟: 200ms
        - 丢包: 15%
        - 高抖动
        """
        return SpeedLimiter(
            max_speed_kbps=50.0,
            latency_ms=200.0,
            packet_loss_rate=0.15,
            jitter_ms=300.0
        )


def test_limiter():
    """测试速度限制器"""
    print("测试速度限制器...")
    
    # 测试数据 100KB
    test_data = b"x" * (100 * 1024)
    
    # 极慢网络测试
    print("\n=== 极慢网络测试 (5KB/s, 800ms延迟, 30%丢包) ===")
    limiter = WeakNetworkSimulator.extreme_slow()
    
    start_time = time.time()
    bytes_received = 0
    chunks = 0
    
    try:
        for chunk in limiter.limit_data(test_data, chunk_size=1024):
            bytes_received += len(chunk)
            chunks += 1
            
            if chunks % 10 == 0:
                elapsed = time.time() - start_time
                speed = bytes_received / 1024 / elapsed if elapsed > 0 else 0
                print(f"  已接收: {bytes_received/1024:.1f}KB, "
                      f"速度: {speed:.2f}KB/s, "
                      f"块数: {chunks}")
    except ConnectionError as e:
        print(f"  连接中断: {e}")
    
    elapsed = time.time() - start_time
    print(f"  总计: {bytes_received/1024:.1f}KB, "
          f"耗时: {elapsed:.2f}s, "
          f"平均速度: {bytes_received/1024/elapsed:.2f}KB/s")


if __name__ == "__main__":
    test_limiter()

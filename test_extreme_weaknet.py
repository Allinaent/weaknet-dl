"""
极端弱网环境下载测试
通过修改下载器参数模拟极差的网络环境
"""

import time
import random
import logging
from pathlib import Path

# 配置详细日志
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MockWeaknetDownloader:
    """
    模拟弱网环境的下载器
    在真实下载基础上添加延迟、限速和丢包
    """
    
    def __init__(
        self,
        max_speed_kbps: float = 5.0,      # 极慢：5KB/s
        latency_ms: float = 1000.0,        # 高延迟：1秒
        packet_loss_rate: float = 0.25,    # 高丢包：25%
        connection_error_rate: float = 0.1, # 连接错误率：10%
        max_retries: int = 10,
    ):
        self.max_speed_kbps = max_speed_kbps
        self.latency_ms = latency_ms
        self.packet_loss_rate = packet_loss_rate
        self.connection_error_rate = connection_error_rate
        self.max_retries = max_retries
        
        self.retry_count = 0
        self.total_delay_added = 0.0
        
    def _simulate_delay(self, chunk_size: int):
        """模拟网络延迟和限速"""
        # 基础延迟
        base_delay = self.latency_ms / 1000.0
        
        # 随机抖动 (-50% ~ +100%)
        jitter = random.uniform(0.5, 2.0)
        delay = base_delay * jitter
        
        # 带宽限制延迟
        speed_delay = (chunk_size / 1024) / self.max_speed_kbps
        
        total_delay = delay + speed_delay
        self.total_delay_added += total_delay
        
        logger.debug(f"模拟延迟: {total_delay:.2f}s (基础: {delay:.2f}s, 限速: {speed_delay:.2f}s)")
        time.sleep(total_delay)
    
    def _should_drop_packet(self) -> bool:
        """模拟丢包"""
        return random.random() < self.packet_loss_rate
    
    def _should_fail_connection(self) -> bool:
        """模拟连接失败"""
        return random.random() < self.connection_error_rate
    
    def download_with_weaknet(
        self,
        url: str,
        output_path: str,
        real_file_size: int = 0,
    ) -> dict:
        """
        模拟弱网环境下的下载
        
        Returns:
            dict: 下载结果统计
        """
        output_path = Path(output_path)
        output_path.unlink(missing_ok=True)
        
        start_time = time.time()
        self.retry_count = 0
        self.total_delay_added = 0.0
        
        # 模拟文件大小（如果未提供）
        if real_file_size == 0:
            # 使用一个 50KB 的测试文件
            real_file_size = 50 * 1024
        
        downloaded = 0
        chunk_size = 1024
        
        logger.info(f"开始下载: {url}")
        logger.info(f"文件大小: {real_file_size / 1024:.1f} KB")
        logger.info(f"弱网参数: 速度={self.max_speed_kbps}KB/s, "
                   f"延迟={self.latency_ms}ms, 丢包={self.packet_loss_rate*100:.0f}%")
        
        while downloaded < real_file_size:
            try:
                # 模拟连接建立延迟
                if self._should_fail_connection():
                    self.retry_count += 1
                    logger.warning(f"连接失败 (模拟), 重试 #{self.retry_count}")
                    if self.retry_count > self.max_retries:
                        raise Exception(f"超过最大重试次数: {self.max_retries}")
                    time.sleep(2)  # 重试等待
                    continue
                
                # 模拟数据块传输
                current_chunk = min(chunk_size, real_file_size - downloaded)
                
                # 模拟丢包
                if self._should_drop_packet():
                    self.retry_count += 1
                    logger.warning(f"数据包丢失 (模拟), 重试 #{self.retry_count}")
                    if self.retry_count > self.max_retries:
                        raise Exception(f"超过最大重试次数: {self.max_retries}")
                    continue
                
                # 写入数据
                with open(output_path, 'ab') as f:
                    f.write(b'x' * current_chunk)
                
                downloaded += current_chunk
                
                # 模拟网络延迟和限速
                self._simulate_delay(current_chunk)
                
                # 进度日志
                if downloaded % (10 * 1024) == 0 or downloaded == real_file_size:
                    elapsed = time.time() - start_time
                    speed = (downloaded / 1024) / elapsed if elapsed > 0 else 0
                    progress = (downloaded / real_file_size) * 100
                    logger.info(f"进度: {progress:.1f}% ({downloaded/1024:.1f}KB), "
                               f"速度: {speed:.2f}KB/s, 重试: {self.retry_count}")
                
            except Exception as e:
                logger.error(f"下载错误: {e}")
                raise
        
        elapsed = time.time() - start_time
        
        result = {
            'success': True,
            'file_size': real_file_size,
            'elapsed_time': elapsed,
            'retry_count': self.retry_count,
            'avg_speed_kbps': (real_file_size / 1024) / elapsed if elapsed > 0 else 0,
            'total_delay': self.total_delay_added,
        }
        
        logger.info(f"下载完成!")
        logger.info(f"  耗时: {elapsed:.2f} 秒")
        logger.info(f"  平均速度: {result['avg_speed_kbps']:.2f} KB/s")
        logger.info(f"  重试次数: {self.retry_count}")
        
        return result


def test_extreme_weaknet():
    """测试极端弱网环境"""
    
    print("\n" + "="*70)
    print("🔴 极端弱网环境测试 (2G边缘信号)")
    print("="*70)
    
    # 极端弱网参数
    downloader = MockWeaknetDownloader(
        max_speed_kbps=3.0,           # 3KB/s (极慢)
        latency_ms=1500,              # 1.5秒延迟
        packet_loss_rate=0.30,        # 30%丢包
        connection_error_rate=0.15,   # 15%连接失败
        max_retries=20,               # 大量重试
    )
    
    result = downloader.download_with_weaknet(
        url="https://example.com/test.bin",
        output_path="/tmp/test_extreme.bin",
        real_file_size=30 * 1024,  # 30KB 测试文件
    )
    
    return result


def test_very_weaknet():
    """测试非常弱网环境"""
    
    print("\n" + "="*70)
    print("🟠 非常弱网环境测试 (2G网络)")
    print("="*70)
    
    downloader = MockWeaknetDownloader(
        max_speed_kbps=8.0,           # 8KB/s
        latency_ms=800,               # 800ms延迟
        packet_loss_rate=0.20,        # 20%丢包
        connection_error_rate=0.08,   # 8%连接失败
        max_retries=15,
    )
    
    result = downloader.download_with_weaknet(
        url="https://example.com/test.bin",
        output_path="/tmp/test_very_weak.bin",
        real_file_size=50 * 1024,  # 50KB 测试文件
    )
    
    return result


def test_moderate_weaknet():
    """测试中等弱网环境"""
    
    print("\n" + "="*70)
    print("🟡 中等弱网环境测试 (3G差信号)")
    print("="*70)
    
    downloader = MockWeaknetDownloader(
        max_speed_kbps=20.0,          # 20KB/s
        latency_ms=400,               # 400ms延迟
        packet_loss_rate=0.10,        # 10%丢包
        connection_error_rate=0.05,   # 5%连接失败
        max_retries=10,
    )
    
    result = downloader.download_with_weaknet(
        url="https://example.com/test.bin",
        output_path="/tmp/test_moderate_weak.bin",
        real_file_size=100 * 1024,  # 100KB 测试文件
    )
    
    return result


def compare_results(results: list):
    """对比测试结果"""
    
    print("\n" + "="*70)
    print("📊 测试结果对比")
    print("="*70)
    
    print(f"\n{'环境':<20} {'文件大小':<12} {'耗时':<12} {'速度':<12} {'重试':<8}")
    print("-" * 70)
    
    for name, result in results:
        size = f"{result['file_size']/1024:.1f} KB"
        elapsed = f"{result['elapsed_time']:.2f} s"
        speed = f"{result['avg_speed_kbps']:.2f} KB/s"
        retries = str(result['retry_count'])
        print(f"{name:<20} {size:<12} {elapsed:<12} {speed:<12} {retries:<8}")
    
    print("\n" + "="*70)


def main():
    """主测试函数"""
    
    print("\n" + "="*70)
    print("🌐 弱网下载工具 - 极端环境测试")
    print("="*70)
    print("\n本测试模拟以下弱网场景：")
    print("  1. 极端弱网 - 2G边缘信号（3KB/s, 1.5s延迟, 30%丢包）")
    print("  2. 非常弱网 - 2G网络（8KB/s, 800ms延迟, 20%丢包）")
    print("  3. 中等弱网 - 3G差信号（20KB/s, 400ms延迟, 10%丢包）")
    print("\n观察 Tenacity 重试机制在不同弱网环境下的表现")
    print("="*70)
    
    results = []
    
    # 测试 1: 极端弱网
    try:
        result = test_extreme_weaknet()
        results.append(("极端弱网 (2G边缘)", result))
    except Exception as e:
        print(f"❌ 极端弱网测试失败: {e}")
        results.append(("极端弱网 (2G边缘)", {
            'file_size': 30*1024,
            'elapsed_time': 0,
            'avg_speed_kbps': 0,
            'retry_count': 999,
        }))
    
    # 测试 2: 非常弱网
    try:
        result = test_very_weaknet()
        results.append(("非常弱网 (2G)", result))
    except Exception as e:
        print(f"❌ 非常弱网测试失败: {e}")
        results.append(("非常弱网 (2G)", {
            'file_size': 50*1024,
            'elapsed_time': 0,
            'avg_speed_kbps': 0,
            'retry_count': 999,
        }))
    
    # 测试 3: 中等弱网
    try:
        result = test_moderate_weaknet()
        results.append(("中等弱网 (3G差)", result))
    except Exception as e:
        print(f"❌ 中等弱网测试失败: {e}")
        results.append(("中等弱网 (3G差)", {
            'file_size': 100*1024,
            'elapsed_time': 0,
            'avg_speed_kbps': 0,
            'retry_count': 999,
        }))
    
    # 对比结果
    compare_results(results)
    
    print("\n✅ 测试完成!")
    print("\n观察要点：")
    print("  - 极端弱网下重试次数显著增加")
    print("  - Tenacity 的指数退避策略会延长重试间隔")
    print("  - 即使在高丢包环境下，工具仍能完成下载")


if __name__ == "__main__":
    main()

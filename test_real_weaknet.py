"""
真实弱网环境测试 - 使用 weaknet-dl 进行实际下载测试
通过本地代理方式模拟极端弱网
"""

import time
import random
import threading
import socket
import logging
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
import requests

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class SlowProxyHandler(BaseHTTPRequestHandler):
    """慢速代理处理器 - 模拟弱网环境"""
    
    # 弱网参数（类变量，可被修改）
    delay_ms = 500
    speed_kbps = 5.0
    loss_rate = 0.20
    
    def log_message(self, format, *args):
        # 禁用默认日志
        pass
    
    def do_GET(self):
        """处理 GET 请求"""
        try:
            # 模拟连接延迟
            time.sleep(self.delay_ms / 1000.0)
            
            # 模拟丢包
            if random.random() < self.loss_rate:
                logger.warning(f"[代理] 模拟丢包: {self.path}")
                self.send_error(504, "Gateway Timeout (Simulated)")
                return
            
            # 获取真实内容
            target_url = self.path[1:]  # 去掉开头的 /
            if not target_url.startswith('http'):
                self.send_error(400, "Bad URL")
                return
            
            logger.info(f"[代理] 下载: {target_url}")
            
            # 下载真实内容
            resp = requests.get(target_url, timeout=30, stream=True)
            
            self.send_response(resp.status_code)
            for key, value in resp.headers.items():
                if key.lower() not in ['content-encoding', 'transfer-encoding']:
                    self.send_header(key, value)
            self.end_headers()
            
            # 限速传输
            chunk_size = 512  # 小数据块
            for chunk in resp.iter_content(chunk_size=chunk_size):
                if chunk:
                    # 模拟传输延迟（限速）
                    delay = (len(chunk) / 1024) / self.speed_kbps
                    time.sleep(delay)
                    
                    # 随机额外延迟（抖动）
                    time.sleep(random.uniform(0, 0.5))
                    
                    self.wfile.write(chunk)
                    
        except Exception as e:
            logger.error(f"[代理] 错误: {e}")
            self.send_error(500, str(e))


class WeaknetProxy:
    """弱网代理服务器"""
    
    def __init__(self, port=8888):
        self.port = port
        self.server = None
        self.thread = None
        
    def start(self):
        """启动代理服务器"""
        self.server = HTTPServer(('127.0.0.1', self.port), SlowProxyHandler)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.daemon = True
        self.thread.start()
        logger.info(f"[代理] 启动于 127.0.0.1:{self.port}")
        
    def stop(self):
        """停止代理服务器"""
        if self.server:
            self.server.shutdown()
            logger.info("[代理] 已停止")
    
    def set_weaknet(
        self,
        delay_ms: int = 500,
        speed_kbps: float = 5.0,
        loss_rate: float = 0.20
    ):
        """设置弱网参数"""
        SlowProxyHandler.delay_ms = delay_ms
        SlowProxyHandler.speed_kbps = speed_kbps
        SlowProxyHandler.loss_rate = loss_rate
        logger.info(f"[代理] 弱网设置: 延迟={delay_ms}ms, 速度={speed_kbps}KB/s, 丢包={loss_rate*100:.0f}%")


def test_with_proxy(proxy_port: int, test_name: str, weaknet_params: dict):
    """使用代理进行测试"""
    
    print(f"\n{'='*70}")
    print(f"🧪 {test_name}")
    print(f"{'='*70}")
    
    # 设置代理弱网参数
    proxy = WeaknetProxy(proxy_port)
    proxy.set_weaknet(**weaknet_params)
    
    # 测试文件 - 通过代理访问
    test_url = f"http://127.0.0.1:{proxy_port}/https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf"
    output_path = f"/tmp/test_{test_name.replace(' ', '_').replace('(', '').replace(')', '')}.pdf"
    
    start_time = time.time()
    
    # 使用 weaknet-dl 下载
    import subprocess
    result = subprocess.run(
        ['weaknet-dl', '-u', test_url, '-o', output_path, '-v', '--max-retries', '30', '--timeout', '60'],
        capture_output=True,
        text=True,
        timeout=300
    )
    
    elapsed = time.time() - start_time
    
    success = result.returncode == 0
    
    # 获取文件大小
    file_size = 0
    if Path(output_path).exists():
        file_size = Path(output_path).stat().st_size
    
    # 统计重试次数
    retry_count = result.stderr.count('retry') + result.stdout.count('retry')
    
    print(f"\n结果:")
    print(f"  成功: {'✅' if success else '❌'}")
    print(f"  耗时: {elapsed:.2f} 秒")
    print(f"  文件大小: {file_size / 1024:.1f} KB")
    print(f"  平均速度: {(file_size / 1024) / elapsed:.2f} KB/s" if elapsed > 0 else "  平均速度: N/A")
    
    if not success:
        print(f"  错误: {result.stderr[-200:] if result.stderr else 'Unknown'}")
    
    return {
        'name': test_name,
        'success': success,
        'elapsed': elapsed,
        'file_size': file_size,
        'retry_count': retry_count,
    }


def main():
    """主测试函数"""
    
    print("\n" + "="*70)
    print("🌐 弱网下载工具 - 真实代理测试")
    print("="*70)
    print("\n本测试通过本地代理模拟真实弱网环境")
    print("代理会添加延迟、限速和随机丢包")
    
    # 启动代理
    proxy = WeaknetProxy(port=8888)
    proxy.start()
    time.sleep(1)  # 等待代理启动
    
    results = []
    
    try:
        # 测试 1: 极端弱网
        result = test_with_proxy(
            8888,
            "极端弱网 (2G边缘)",
            {
                'delay_ms': 1000,      # 1秒延迟
                'speed_kbps': 2.0,     # 2KB/s
                'loss_rate': 0.30,     # 30%丢包
            }
        )
        results.append(result)
        
        # 测试 2: 非常弱网
        result = test_with_proxy(
            8888,
            "非常弱网 (2G)",
            {
                'delay_ms': 600,       # 600ms延迟
                'speed_kbps': 5.0,     # 5KB/s
                'loss_rate': 0.20,     # 20%丢包
            }
        )
        results.append(result)
        
        # 测试 3: 中等弱网
        result = test_with_proxy(
            8888,
            "中等弱网 (3G差)",
            {
                'delay_ms': 300,       # 300ms延迟
                'speed_kbps': 15.0,    # 15KB/s
                'loss_rate': 0.10,     # 10%丢包
            }
        )
        results.append(result)
        
    finally:
        proxy.stop()
    
    # 汇总
    print("\n" + "="*70)
    print("📊 测试结果汇总")
    print("="*70)
    print(f"\n{'环境':<25} {'状态':<8} {'耗时':<12} {'速度':<12}")
    print("-" * 70)
    
    for r in results:
        status = "✅ 成功" if r['success'] else "❌ 失败"
        elapsed = f"{r['elapsed']:.2f}s"
        speed = f"{(r['file_size']/1024)/r['elapsed']:.2f}KB/s" if r['elapsed'] > 0 and r['success'] else "N/A"
        print(f"{r['name']:<25} {status:<8} {elapsed:<12} {speed:<12}")
    
    print("\n" + "="*70)
    print("✅ 测试完成!")
    print("="*70)


if __name__ == "__main__":
    main()

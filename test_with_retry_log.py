"""
带重试日志的弱网测试
展示 Tenacity 重试机制的具体行为
"""

import time
import random
import threading
import logging
from http.server import HTTPServer, BaseHTTPRequestHandler
import requests
import subprocess
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class UnstableProxyHandler(BaseHTTPRequestHandler):
    """不稳定代理处理器 - 模拟频繁断线"""
    
    # 弱网参数
    delay_ms = 800
    speed_kbps = 3.0  # 极慢 3KB/s
    loss_rate = 0.35   # 35%丢包
    connection_fail_rate = 0.20  # 20%连接失败
    
    request_count = 0
    
    def log_message(self, format, *args):
        pass
    
    def do_HEAD(self):
        """处理 HEAD 请求（获取文件大小）"""
        self._handle_request(head_only=True)
    
    def do_GET(self):
        """处理 GET 请求"""
        self._handle_request(head_only=False)
    
    def _handle_request(self, head_only=False):
        UnstableProxyHandler.request_count += 1
        req_id = UnstableProxyHandler.request_count
        
        try:
            # 模拟连接建立延迟
            time.sleep(self.delay_ms / 1000.0)
            
            # 模拟连接失败
            if random.random() < self.connection_fail_rate:
                logger.warning(f"[代理] 请求#{req_id}: 连接失败 (模拟)")
                self.send_error(503, "Service Unavailable (Simulated)")
                return
            
            # 获取目标URL
            target_url = self.path[1:]
            if not target_url.startswith('http'):
                self.send_error(400, "Bad URL")
                return
            
            logger.info(f"[代理] 请求#{req_id}: {target_url[:60]}...")
            
            # 获取真实响应
            if head_only:
                resp = requests.head(target_url, timeout=10, allow_redirects=True)
            else:
                resp = requests.get(target_url, timeout=10, stream=True)
            
            # 模拟响应阶段丢包
            if random.random() < self.loss_rate:
                logger.warning(f"[代理] 请求#{req_id}: 响应丢包 (模拟)")
                self.send_error(504, "Gateway Timeout (Simulated)")
                return
            
            self.send_response(resp.status_code)
            for key, value in resp.headers.items():
                if key.lower() not in ['content-encoding', 'transfer-encoding', 'connection']:
                    self.send_header(key, value)
            self.end_headers()
            
            if not head_only:
                # 极慢速传输
                chunk_size = 256  # 很小的块
                bytes_sent = 0
                
                for chunk in resp.iter_content(chunk_size=chunk_size):
                    if chunk:
                        # 模拟传输丢包
                        if random.random() < self.loss_rate * 0.5:
                            logger.warning(f"[代理] 请求#{req_id}: 传输中断 (模拟)")
                            return  # 突然关闭连接
                        
                        # 限速：每KB需要 1/speed_kbps 秒
                        delay = (len(chunk) / 1024) / self.speed_kbps
                        time.sleep(delay)
                        
                        # 随机抖动
                        time.sleep(random.uniform(0, 1.0))
                        
                        try:
                            self.wfile.write(chunk)
                            bytes_sent += len(chunk)
                        except (BrokenPipeError, ConnectionResetError):
                            logger.warning(f"[代理] 请求#{req_id}: 客户端断开")
                            return
                
                logger.info(f"[代理] 请求#{req_id}: 完成, 发送 {bytes_sent} bytes")
                    
        except Exception as e:
            logger.error(f"[代理] 请求#{req_id}: 错误 - {e}")
            try:
                self.send_error(500, str(e))
            except:
                pass


def run_test():
    """运行弱网测试"""
    
    print("\n" + "="*70)
    print("🔴 极端弱网环境测试 - 展示 Tenacity 重试机制")
    print("="*70)
    print("\n网络参数:")
    print("  - 延迟: 800ms")
    print("  - 带宽: 3KB/s (极慢)")
    print("  - 丢包: 35%")
    print("  - 连接失败: 20%")
    print("\n这将触发 weaknet-dl 的 Tenacity 重试机制")
    print("="*70)
    
    # 启动代理
    server = HTTPServer(('127.0.0.1', 9999), UnstableProxyHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.daemon = True
    thread.start()
    logger.info("[代理] 启动于 127.0.0.1:9999")
    time.sleep(1)
    
    try:
        # 测试文件（约13KB）
        real_url = "https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf"
        proxy_url = f"http://127.0.0.1:9999/{real_url}"
        output_path = "/tmp/test_extreme_weaknet.pdf"
        
        Path(output_path).unlink(missing_ok=True)
        
        print(f"\n开始下载: {real_url}")
        print(f"文件大小: ~13KB")
        print(f"预期下载时间: >40秒 (理论值)")
        print("-"*70)
        
        start_time = time.time()
        
        # 使用 weaknet-dl 下载，增加重试次数
        result = subprocess.run(
            [
                'weaknet-dl',
                '-u', proxy_url,
                '-o', output_path,
                '-v',
                '--max-retries', '50',      # 大量重试
                '--timeout', '30',           # 单次超时30秒
                '--min-wait', '2',           # 最小等待2秒
                '--max-wait', '30',          # 最大等待30秒
            ],
            capture_output=True,
            text=True,
            timeout=600  # 整体超时10分钟
        )
        
        elapsed = time.time() - start_time
        
        print("\n" + "="*70)
        print("📊 测试结果")
        print("="*70)
        
        # 解析输出
        output = result.stdout + result.stderr
        
        # 统计重试
        retry_count = output.count('Retrying') + output.count('retry')
        warning_count = output.count('WARNING')
        
        print(f"\n退出码: {result.returncode}")
        print(f"总耗时: {elapsed:.2f} 秒")
        print(f"代理请求数: {UnstableProxyHandler.request_count}")
        
        if result.returncode == 0:
            file_size = Path(output_path).stat().st_size if Path(output_path).exists() else 0
            print(f"文件大小: {file_size / 1024:.1f} KB")
            print(f"平均速度: {(file_size / 1024) / elapsed:.2f} KB/s" if elapsed > 0 else "平均速度: N/A")
            print(f"✅ 下载成功!")
        else:
            print(f"❌ 下载失败")
        
        print(f"\n重试统计:")
        print(f"  - Tenacity 重试: {retry_count} 次")
        print(f"  - 警告日志: {warning_count} 条")
        
        # 显示关键日志
        print(f"\n关键日志片段:")
        lines = output.split('\n')
        for line in lines:
            if 'Retrying' in line or 'retry' in line.lower() or 'warning' in line.lower():
                print(f"  {line}")
        
        if result.returncode != 0:
            print(f"\n错误输出:")
            print(result.stderr[-500:] if result.stderr else "无")
        
        print("\n" + "="*70)
        print("观察要点:")
        print("  1. 高丢包率导致频繁的连接重试")
        print("  2. Tenacity 的指数退避会增加重试间隔")
        print("  3. 断点续传机制确保下载进度不丢失")
        print("  4. 即使在高丢包环境下，下载最终成功")
        print("="*70)
        
    finally:
        server.shutdown()
        logger.info("[代理] 已停止")


if __name__ == "__main__":
    run_test()

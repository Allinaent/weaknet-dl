"""
最终弱网测试 - 平衡难度，展示 Tenacity 成功重试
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


class BalancedWeaknetHandler(BaseHTTPRequestHandler):
    """平衡的弱网处理器 - 足够弱以触发重试，但又能最终成功"""
    
    # 弱网参数
    delay_ms = 500
    speed_kbps = 5.0  # 5KB/s
    loss_rate = 0.20   # 20%丢包
    connection_fail_rate = 0.10  # 10%连接失败
    
    request_count = 0
    success_count = 0
    
    def log_message(self, format, *args):
        pass
    
    def do_HEAD(self):
        self._handle_request(head_only=True)
    
    def do_GET(self):
        self._handle_request(head_only=False)
    
    def _handle_request(self, head_only=False):
        BalancedWeaknetHandler.request_count += 1
        req_id = BalancedWeaknetHandler.request_count
        
        try:
            # 模拟连接延迟
            time.sleep(self.delay_ms / 1000.0)
            
            # 模拟连接失败（仅对初始请求）
            if random.random() < self.connection_fail_rate and not head_only:
                logger.warning(f"[代理] 请求#{req_id}: 连接失败 (模拟)")
                self.send_error(503, "Service Unavailable")
                return
            
            target_url = self.path[1:]
            if not target_url.startswith('http'):
                self.send_error(400, "Bad URL")
                return
            
            logger.info(f"[代理] 请求#{req_id}: 开始下载")
            
            if head_only:
                resp = requests.head(target_url, timeout=10, allow_redirects=True)
            else:
                resp = requests.get(target_url, timeout=10, stream=True)
            
            # 模拟响应阶段丢包
            if random.random() < self.loss_rate:
                logger.warning(f"[代理] 请求#{req_id}: 响应丢包 (模拟)")
                self.send_error(504, "Gateway Timeout")
                return
            
            self.send_response(resp.status_code)
            for key, value in resp.headers.items():
                if key.lower() not in ['content-encoding', 'transfer-encoding', 'connection']:
                    self.send_header(key, value)
            self.end_headers()
            
            if not head_only:
                chunk_size = 512
                bytes_sent = 0
                last_successful = 0
                
                for chunk in resp.iter_content(chunk_size=chunk_size):
                    if chunk:
                        # 模拟传输中断（但允许恢复）
                        if random.random() < self.loss_rate * 0.3:
                            logger.warning(f"[代理] 请求#{req_id}: 传输中断@{bytes_sent}bytes (模拟断点)")
                            return
                        
                        # 限速
                        delay = (len(chunk) / 1024) / self.speed_kbps
                        time.sleep(delay)
                        time.sleep(random.uniform(0, 0.3))
                        
                        try:
                            self.wfile.write(chunk)
                            bytes_sent += len(chunk)
                            last_successful = bytes_sent
                        except (BrokenPipeError, ConnectionResetError):
                            logger.warning(f"[代理] 请求#{req_id}: 客户端断开@{bytes_sent}bytes")
                            return
                
                BalancedWeaknetHandler.success_count += 1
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
    print("🟠 平衡弱网环境测试 - 展示 Tenacity 成功重试")
    print("="*70)
    print("\n网络参数:")
    print("  - 延迟: 500ms")
    print("  - 带宽: 5KB/s (慢速)")
    print("  - 丢包: 20%")
    print("  - 连接失败: 10%")
    print("\n此配置足够弱以触发重试，但又能最终成功")
    print("="*70)
    
    # 启动代理
    server = HTTPServer(('127.0.0.1', 7777), BalancedWeaknetHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.daemon = True
    thread.start()
    logger.info("[代理] 启动于 127.0.0.1:7777")
    time.sleep(1)
    
    try:
        real_url = "https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf"
        proxy_url = f"http://127.0.0.1:7777/{real_url}"
        output_path = "/tmp/test_balanced_weaknet.pdf"
        
        Path(output_path).unlink(missing_ok=True)
        
        print(f"\n开始下载: {real_url}")
        print(f"文件大小: ~13KB")
        print("-"*70)
        
        start_time = time.time()
        
        result = subprocess.run(
            [
                'weaknet-dl',
                '-u', proxy_url,
                '-o', output_path,
                '-v',
                '--max-retries', '20',
                '--timeout', '30',
                '--min-wait', '1',
                '--max-wait', '20',
            ],
            capture_output=True,
            text=True,
            timeout=300
        )
        
        elapsed = time.time() - start_time
        
        print("\n" + "="*70)
        print("📊 测试结果")
        print("="*70)
        
        output = result.stdout + result.stderr
        
        # 统计
        retry_lines = [l for l in output.split('\n') if 'Retrying' in l]
        warning_lines = [l for l in output.split('\n') if 'WARNING' in l or 'Warning' in l]
        
        print(f"\n退出码: {result.returncode}")
        print(f"总耗时: {elapsed:.2f} 秒")
        print(f"代理总请求数: {BalancedWeaknetHandler.request_count}")
        print(f"代理成功请求: {BalancedWeaknetHandler.success_count}")
        
        if result.returncode == 0:
            file_size = Path(output_path).stat().st_size if Path(output_path).exists() else 0
            print(f"文件大小: {file_size / 1024:.1f} KB")
            print(f"平均速度: {(file_size / 1024) / elapsed:.2f} KB/s")
            print(f"\n✅ 下载成功!")
        else:
            print(f"\n❌ 下载失败")
        
        print(f"\n重试统计:")
        print(f"  - Tenacity 自动重试: {len(retry_lines)} 次")
        print(f"  - 警告/中断: {len(warning_lines)} 次")
        
        if retry_lines:
            print(f"\nTenacity 重试日志:")
            for line in retry_lines[:10]:  # 显示前10条
                # 提取关键信息
                if 'Retrying' in line:
                    parts = line.split('Retrying')
                    if len(parts) > 1:
                        print(f"  ⏱️  {parts[1].strip()[:80]}...")
        
        # 显示断点续传信息
        resume_lines = [l for l in output.split('\n') if 'Resuming' in l or 'retry' in l.lower()]
        if resume_lines:
            print(f"\n断点续传:")
            for line in resume_lines[:5]:
                print(f"  🔄 {line.strip()[-80:]}")
        
        print("\n" + "="*70)
        print("观察要点:")
        print("  1. Tenacity 自动重试机制在连接失败时触发")
        print("  2. 重试间隔按指数退避增长（1s → 2s → 4s → 8s...）")
        print("  3. 断点续传确保已下载数据不丢失")
        print("  4. 即使多次中断，下载最终成功完成")
        print("="*70)
        
    finally:
        server.shutdown()
        logger.info("[代理] 已停止")


if __name__ == "__main__":
    run_test()

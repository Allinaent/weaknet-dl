"""
弱网下载测试脚本
对比正常网络和弱网环境下的下载表现
"""

import subprocess
import time
import sys
from pathlib import Path


def run_test(
    test_name: str,
    url: str,
    output: str,
    extra_args: list = None
) -> dict:
    """
    运行单次下载测试
    
    Returns:
        dict: 测试结果
    """
    print(f"\n{'='*60}")
    print(f"🧪 {test_name}")
    print(f"{'='*60}")
    
    # 清理之前的下载文件
    Path(output).unlink(missing_ok=True)
    
    cmd = [
        'weaknet-dl',
        '-u', url,
        '-o', output,
        '-v'
    ]
    if extra_args:
        cmd.extend(extra_args)
    
    start_time = time.time()
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5分钟超时
        )
        elapsed = time.time() - start_time
        
        success = result.returncode == 0
        
        # 获取文件大小
        file_size = 0
        if Path(output).exists():
            file_size = Path(output).stat().st_size
        
        return {
            'name': test_name,
            'success': success,
            'elapsed': elapsed,
            'file_size': file_size,
            'stdout': result.stdout,
            'stderr': result.stderr,
        }
    except subprocess.TimeoutExpired:
        return {
            'name': test_name,
            'success': False,
            'elapsed': 300,
            'file_size': 0,
            'stdout': '',
            'stderr': 'Timeout',
        }


def print_result(result: dict):
    """打印测试结果"""
    if result['success']:
        print(f"\n✅ {result['name']} - 成功")
        print(f"   耗时: {result['elapsed']:.2f} 秒")
        if result['file_size'] > 0:
            size_mb = result['file_size'] / (1024 * 1024)
            speed = size_mb / result['elapsed'] if result['elapsed'] > 0 else 0
            print(f"   文件大小: {size_mb:.2f} MB")
            print(f"   平均速度: {speed:.2f} MB/s")
    else:
        print(f"\n❌ {result['name']} - 失败")
        print(f"   耗时: {result['elapsed']:.2f} 秒")
        if result['stderr']:
            print(f"   错误: {result['stderr'][:200]}")


def main():
    """主测试流程"""
    print("\n" + "="*60)
    print("🌐 弱网下载工具测试")
    print("="*60)
    
    # 测试文件 - 使用不同大小的文件
    test_files = [
        # 小文件 (~10KB)
        {
            'name': '小文件测试',
            'url': 'https://www.google.com/robots.txt',
            'output': '/tmp/test_small.txt'
        },
        # 中等文件 (~1MB)
        {
            'name': '中等文件测试',
            'url': 'https://speed.hetzner.de/1MB.bin',
            'output': '/tmp/test_medium.bin'
        },
    ]
    
    results = []
    
    # ===== 测试 1: 正常网络 =====
    print("\n📡 阶段 1: 正常网络环境")
    print("-" * 60)
    
    for test_file in test_files:
        result = run_test(
            f"正常网络 - {test_file['name']}",
            test_file['url'],
            test_file['output']
        )
        results.append(result)
        print_result(result)
    
    # ===== 测试 2: 轻微弱网 =====
    print("\n\n📡 阶段 2: 轻微弱网环境（不稳定WiFi模拟）")
    print("-" * 60)
    
    input("\n⚠️  请手动启用轻微弱网环境:\n"
          "   sudo python3 network_simulator.py --slight\n"
          "   按 Enter 继续...")
    
    time.sleep(2)  # 等待网络稳定
    
    for test_file in test_files:
        result = run_test(
            f"轻微弱网 - {test_file['name']}",
            test_file['url'],
            test_file['output']
        )
        results.append(result)
        print_result(result)
    
    # ===== 测试 3: 中等弱网 =====
    print("\n\n📡 阶段 3: 中等弱网环境（3G网络模拟）")
    print("-" * 60)
    
    input("\n⚠️  请手动启用中等弱网环境:\n"
          "   sudo python3 network_simulator.py --moderate\n"
          "   按 Enter 继续...")
    
    time.sleep(2)
    
    for test_file in test_files:
        result = run_test(
            f"中等弱网 - {test_file['name']}",
            test_file['url'],
            test_file['output']
        )
        results.append(result)
        print_result(result)
    
    # ===== 测试 4: 极端弱网 =====
    print("\n\n📡 阶段 4: 极端弱网环境（2G网络模拟）")
    print("-" * 60)
    
    input("\n⚠️  请手动启用极端弱网环境:\n"
          "   sudo python3 network_simulator.py --extreme\n"
          "   按 Enter 继续...")
    
    time.sleep(2)
    
    for test_file in test_files:
        result = run_test(
            f"极端弱网 - {test_file['name']}",
            test_file['url'],
            test_file['output']
        )
        results.append(result)
        print_result(result)
    
    # ===== 恢复网络 =====
    print("\n\n📡 恢复网络")
    print("-" * 60)
    input("\n⚠️  请手动恢复正常网络:\n"
          "   sudo python3 network_simulator.py --cleanup\n"
          "   按 Enter 结束测试...")
    
    # ===== 汇总报告 =====
    print("\n\n" + "="*60)
    print("📊 测试汇总报告")
    print("="*60)
    
    success_count = sum(1 for r in results if r['success'])
    total_count = len(results)
    
    print(f"\n总测试数: {total_count}")
    print(f"成功: {success_count}")
    print(f"失败: {total_count - success_count}")
    print(f"成功率: {success_count/total_count*100:.1f}%")
    
    print("\n详细结果:")
    for r in results:
        status = "✅" if r['success'] else "❌"
        print(f"  {status} {r['name']}: {r['elapsed']:.2f}s")
    
    print("\n" + "="*60)
    print("测试完成!")
    print("="*60)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n测试被用户中断")
        sys.exit(1)

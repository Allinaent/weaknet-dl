"""
macOS 弱网环境模拟器
使用 pfctl 和 dnctl 进行网络流量控制
"""

import subprocess
import sys
import argparse
import logging

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


class NetworkSimulator:
    """macOS 网络模拟器"""
    
    def __init__(self):
        self.interface = self._get_default_interface()
        
    def _get_default_interface(self) -> str:
        """获取默认网络接口"""
        try:
            result = subprocess.run(
                ['route', '-n', 'get', 'default'],
                capture_output=True,
                text=True
            )
            for line in result.stdout.split('\n'):
                if 'interface:' in line:
                    return line.split(':')[-1].strip()
        except Exception:
            pass
        return 'en0'  # 默认回退
    
    def _run_command(self, cmd: list, sudo: bool = True) -> bool:
        """运行系统命令"""
        if sudo:
            cmd = ['sudo'] + cmd
        try:
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0 and result.stderr:
                logger.debug(f"Command stderr: {result.stderr}")
            return result.returncode == 0
        except Exception as e:
            logger.error(f"Command failed: {e}")
            return False
    
    def setup_weak_network(
        self,
        delay_ms: int = 200,
        loss_percent: int = 5,
        bandwidth_kbps: int = 500,
    ):
        """
        配置弱网环境
        
        Args:
            delay_ms: 延迟（毫秒）
            loss_percent: 丢包率（%）
            bandwidth_kbps: 带宽限制（Kbps）
        """
        logger.info(f"🌐 正在配置弱网环境...")
        logger.info(f"   接口: {self.interface}")
        logger.info(f"   延迟: {delay_ms}ms")
        logger.info(f"   丢包: {loss_percent}%")
        logger.info(f"   带宽: {bandwidth_kbps}Kbps")
        
        # 清理现有规则
        self.cleanup()
        
        # 创建管道规则
        commands = [
            # 加载 pf 锚点
            ['pfctl', '-E'],
            
            # 配置 dnctl 管道
            ['dnctl', 'pipe', '1', 'config', 
             'delay', f'{delay_ms}ms',
             'bw', f'{bandwidth_kbps}Kbit/s',
             'plr', f'{loss_percent / 100}'],
            
            ['dnctl', 'pipe', '2', 'config', 
             'delay', f'{delay_ms}ms',
             'bw', f'{bandwidth_kbps}Kbit/s',
             'plr', f'{loss_percent / 100}'],
        ]
        
        for cmd in commands:
            self._run_command(cmd)
        
        # 创建 pf 规则文件
        pf_rules = f"""
# 弱网模拟规则
dummynet-anchor "weaknet"
anchor "weaknet" {{
    dummynet in on {self.interface} proto tcp from any to any pipe 1
    dummynet out on {self.interface} proto tcp from any to any pipe 2
}}
"""
        
        # 写入规则文件
        with open('/tmp/weaknet_pf.conf', 'w') as f:
            f.write(pf_rules)
        
        # 应用 pf 规则
        self._run_command(['pfctl', '-f', '/tmp/weaknet_pf.conf'])
        self._run_command(['pfctl', '-e'])
        
        logger.info("✅ 弱网环境已启用")
        
    def setup_extreme_weak_network(self):
        """配置极端弱网环境（高延迟、高丢包、限速）"""
        logger.info("🔴 启用极端弱网模式（2G网络模拟）")
        self.setup_weak_network(
            delay_ms=500,      # 500ms 延迟
            loss_percent=15,   # 15% 丢包
            bandwidth_kbps=100 # 100Kbps (约 12.5KB/s)
        )
    
    def setup_moderate_weak_network(self):
        """配置中等弱网环境"""
        logger.info("🟡 启用中等弱网模式（3G网络模拟）")
        self.setup_weak_network(
            delay_ms=200,      # 200ms 延迟
            loss_percent=5,    # 5% 丢包
            bandwidth_kbps=500 # 500Kbps (约 62KB/s)
        )
    
    def setup_slight_weak_network(self):
        """配置轻微弱网环境"""
        logger.info("🟢 启用轻微弱网模式（不稳定WiFi）")
        self.setup_weak_network(
            delay_ms=100,       # 100ms 延迟
            loss_percent=2,     # 2% 丢包
            bandwidth_kbps=2000 # 2Mbps
        )
    
    def cleanup(self):
        """清理网络规则，恢复正常网络"""
        logger.info("🧹 清理网络规则...")
        
        # 禁用 pf
        self._run_command(['pfctl', '-d'])
        
        # 清理 dnctl 管道
        self._run_command(['dnctl', '-q', 'flush'])
        
        # 清理 pf 规则
        self._run_command(['pfctl', '-F', 'all'])
        
        logger.info("✅ 网络已恢复正常")
    
    def show_status(self):
        """显示当前网络状态"""
        logger.info("\n📊 当前网络规则状态:")
        
        # 显示 dnctl 管道
        result = subprocess.run(
            ['dnctl', 'pipe', 'show'],
            capture_output=True,
            text=True
        )
        if result.stdout:
            logger.info("\nDummynet Pipes:")
            print(result.stdout)
        
        # 显示 pf 状态
        result = subprocess.run(
            ['sudo', 'pfctl', '-s', 'rules'],
            capture_output=True,
            text=True
        )
        if result.stdout:
            logger.info("PF Rules:")
            print(result.stdout)


def main():
    parser = argparse.ArgumentParser(
        description='macOS 弱网环境模拟器',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  sudo python network_simulator.py --slight    # 轻微弱网
  sudo python network_simulator.py --moderate  # 中等弱网
  sudo python network_simulator.py --extreme   # 极端弱网
  sudo python network_simulator.py --custom --delay 300 --loss 10 --bw 200
  sudo python network_simulator.py --cleanup   # 恢复正常
        '''
    )
    
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--slight', action='store_true', help='轻微弱网（不稳定WiFi）')
    group.add_argument('--moderate', action='store_true', help='中等弱网（3G）')
    group.add_argument('--extreme', action='store_true', help='极端弱网（2G）')
    group.add_argument('--custom', action='store_true', help='自定义弱网参数')
    group.add_argument('--cleanup', action='store_true', help='恢复正常网络')
    group.add_argument('--status', action='store_true', help='查看当前状态')
    
    parser.add_argument('--delay', type=int, default=200, help='延迟(毫秒)')
    parser.add_argument('--loss', type=int, default=5, help='丢包率(百分比)')
    parser.add_argument('--bw', type=int, default=500, help='带宽(Kbps)')
    
    args = parser.parse_args()
    
    simulator = NetworkSimulator()
    
    if args.slight:
        simulator.setup_slight_weak_network()
    elif args.moderate:
        simulator.setup_moderate_weak_network()
    elif args.extreme:
        simulator.setup_extreme_weak_network()
    elif args.custom:
        simulator.setup_weak_network(
            delay_ms=args.delay,
            loss_percent=args.loss,
            bandwidth_kbps=args.bw
        )
    elif args.cleanup:
        simulator.cleanup()
    elif args.status:
        simulator.show_status()


if __name__ == '__main__':
    main()

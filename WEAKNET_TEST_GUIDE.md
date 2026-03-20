# macOS 弱网环境测试指南

## 概述

本指南介绍如何在 macOS 上使用 `pfctl` 和 `dnctl` 模拟弱网环境，并测试 `weaknet-dl` 的下载稳定性。

## 前提条件

- macOS 系统（10.12+）
- 管理员权限（sudo）
- 已安装 `weaknet-dl`

## 弱网模拟原理

macOS 使用以下工具进行网络流量控制：

1. **dnctl** - 配置网络管道（dummynet），用于添加延迟、丢包和带宽限制
2. **pfctl** - 包过滤器，将流量导向 dummynet 管道

## 快速开始

### 1. 查看当前网络状态

```bash
# 查看当前网络接口
ifconfig | grep -E "^en|^utun"

# 查看 dnctl 管道状态
sudo dnctl pipe show

# 查看 pf 规则
sudo pfctl -s rules
```

### 2. 配置弱网环境

#### 方案 A：轻微弱网（不稳定 WiFi 模拟）

```bash
# 清理现有规则
sudo dnctl -q flush
sudo pfctl -d

# 创建管道（100ms延迟，2%丢包，2Mbps带宽）
sudo dnctl pipe 1 config delay 100ms bw 2000Kbit/s plr 0.02
sudo dnctl pipe 2 config delay 100ms bw 2000Kbit/s plr 0.02

# 创建 pf 规则文件
cat > /tmp/pf_weaknet.conf << 'EOF'
dummynet-anchor "weaknet"
anchor "weaknet" {
    dummynet in on utun4 proto tcp from any to any pipe 1
    dummynet out on utun4 proto tcp from any to any pipe 2
}
EOF

# 应用规则
sudo pfctl -f /tmp/pf_weaknet.conf
sudo pfctl -e
```

#### 方案 B：中等弱网（3G 网络模拟）

```bash
# 清理现有规则
sudo dnctl -q flush
sudo pfctl -d

# 创建管道（200ms延迟，5%丢包，500Kbps带宽）
sudo dnctl pipe 1 config delay 200ms bw 500Kbit/s plr 0.05
sudo dnctl pipe 2 config delay 200ms bw 500Kbit/s plr 0.05

# 创建 pf 规则文件
cat > /tmp/pf_weaknet.conf << 'EOF'
dummynet-anchor "weaknet"
anchor "weaknet" {
    dummynet in on utun4 proto tcp from any to any pipe 1
    dummynet out on utun4 proto tcp from any to any pipe 2
}
EOF

# 应用规则
sudo pfctl -f /tmp/pf_weaknet.conf
sudo pfctl -e
```

#### 方案 C：极端弱网（2G 网络模拟）

```bash
# 清理现有规则
sudo dnctl -q flush
sudo pfctl -d

# 创建管道（500ms延迟，15%丢包，100Kbps带宽）
sudo dnctl pipe 1 config delay 500ms bw 100Kbit/s plr 0.15
sudo dnctl pipe 2 config delay 500ms bw 100Kbit/s plr 0.15

# 创建 pf 规则文件
cat > /tmp/pf_weaknet.conf << 'EOF'
dummynet-anchor "weaknet"
anchor "weaknet" {
    dummynet in on utun4 proto tcp from any to any pipe 1
    dummynet out on utun4 proto tcp from any to any pipe 2
}
EOF

# 应用规则
sudo pfctl -f /tmp/pf_weaknet.conf
sudo pfctl -e
```

**注意**：请将 `utun4` 替换为你的实际网络接口（使用 `route -n get default` 查看）

### 3. 测试下载

#### 正常网络测试

```bash
# 先清理规则，确保正常网络
sudo dnctl -q flush
sudo pfctl -d

# 测试下载
weaknet-dl -u https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf \
  -o /tmp/test_normal.pdf -v
```

#### 弱网环境测试

```bash
# 配置弱网（以中等弱网为例）
sudo dnctl pipe 1 config delay 200ms bw 500Kbit/s plr 0.05
sudo dnctl pipe 2 config delay 200ms bw 500Kbit/s plr 0.05

# 创建并应用 pf 规则
cat > /tmp/pf_weaknet.conf << 'EOF'
dummynet-anchor "weaknet"
anchor "weaknet" {
    dummynet in on utun4 proto tcp from any to any pipe 1
    dummynet out on utun4 proto tcp from any to any pipe 2
}
EOF
sudo pfctl -f /tmp/pf_weaknet.conf
sudo pfctl -e

# 测试下载
weaknet-dl -u https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf \
  -o /tmp/test_weak.pdf -v
```

### 4. 恢复网络

```bash
# 禁用 pf
sudo pfctl -d

# 清理 dnctl 管道
sudo dnctl -q flush

# 清理 pf 规则
sudo pfctl -F all

# 验证
ping www.google.com
```

## 自动化测试脚本

使用提供的 `network_simulator.py` 脚本简化操作：

```bash
# 轻微弱网
sudo python3 network_simulator.py --slight

# 中等弱网
sudo python3 network_simulator.py --moderate

# 极端弱网
sudo python3 network_simulator.py --extreme

# 自定义参数
sudo python3 network_simulator.py --custom --delay 300 --loss 10 --bw 200

# 恢复网络
sudo python3 network_simulator.py --cleanup

# 查看状态
sudo python3 network_simulator.py --status
```

## 完整测试流程

运行自动化测试脚本：

```bash
sudo python3 test_weaknet.py
```

该脚本会：
1. 测试正常网络下载
2. 提示你启用弱网环境并测试
3. 对比不同网络条件下的下载表现
4. 生成测试报告

## 预期结果

| 网络环境 | 延迟 | 丢包 | 带宽 | 预期表现 |
|---------|------|------|------|---------|
| 正常网络 | <50ms | 0% | 无限制 | 快速下载，无重试 |
| 轻微弱网 | 100ms | 2% | 2Mbps | 可能有1-2次重试 |
| 中等弱网 | 200ms | 5% | 500Kbps | 多次重试，但仍成功 |
| 极端弱网 | 500ms | 15% | 100Kbps | 频繁重试，可能超时 |

## 故障排除

### 1. 规则不生效

```bash
# 检查 pf 是否启用
sudo pfctl -s info

# 检查管道配置
sudo dnctl pipe show

# 检查接口名称是否正确
route -n get default | grep interface
```

### 2. 无法访问网络

```bash
# 立即恢复网络
sudo pfctl -d
sudo dnctl -q flush
```

### 3. 下载仍然很快

- 确认使用了正确的网络接口
- 检查是否有多网卡（WiFi + 有线）
- 尝试重启 pf：
  ```bash
  sudo pfctl -d
  sudo pfctl -e
  ```

## 参数说明

| 参数 | 说明 | 示例 |
|------|------|------|
| `delay` | 网络延迟 | `delay 200ms` |
| `bw` | 带宽限制 | `bw 500Kbit/s` |
| `plr` | 丢包率 | `plr 0.05` (5%) |

## 注意事项

1. **管理员权限**：所有网络控制命令需要 `sudo`
2. **接口名称**：根据你的网络接口调整（en0, en1, utun4 等）
3. **测试完成后**：务必执行清理命令恢复网络
4. **VPN/代理**：如果使用了 VPN，可能需要调整配置

## 参考

- [macOS dummynet 文档](https://man.freebsd.org/cgi/man.cgi?query=dummynet)
- [macOS pfctl 文档](https://man.freebsd.org/cgi/man.cgi?query=pfctl)

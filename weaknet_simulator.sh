#!/bin/bash
# macOS 弱网模拟脚本
# 使用 dnctl 和 pfctl 模拟网络延迟、丢包和带宽限制

set -e

PIPE_NAME="weaknet_pipe"
ANCHOR_NAME="weaknet"

usage() {
    echo "用法: $0 <命令> [选项]"
    echo ""
    echo "命令:"
    echo "  start   启动弱网模拟"
    echo "  stop    停止弱网模拟"
    echo "  status  查看当前状态"
    echo ""
    echo "弱网模式 (用于 start 命令):"
    echo "  --latency <ms>       延迟时间 (默认: 200ms)"
    echo "  --jitter <ms>        抖动范围 (默认: 50ms)"
    echo "  --loss <percent>     丢包率 (默认: 5%)"
    echo "  --bandwidth <Kbps>   带宽限制 (默认: 100Kbps)"
    echo "  --preset <name>      预设模式: good, normal, poor, terrible"
    echo ""
    echo "示例:"
    echo "  $0 start --preset poor"
    echo "  $0 start --latency 500 --loss 10 --bandwidth 50"
    echo "  $0 stop"
    exit 1
}

check_root() {
    if [ "$EUID" -ne 0 ]; then
        echo "错误: 需要 root 权限，请使用 sudo 运行"
        exit 1
    fi
}

get_preset() {
    local preset=$1
    case $preset in
        good)
            LATENCY=50
            JITTER=10
            LOSS=1
            BANDWIDTH=1000
            ;;
        normal)
            LATENCY=100
            JITTER=20
            LOSS=2
            BANDWIDTH=500
            ;;
        poor)
            LATENCY=300
            JITTER=100
            LOSS=5
            BANDWIDTH=100
            ;;
        terrible)
            LATENCY=500
            JITTER=200
            LOSS=15
            BANDWIDTH=50
            ;;
        *)
            echo "未知预设模式: $preset"
            usage
            ;;
    esac
}

start_weaknet() {
    check_root
    
    LATENCY=${LATENCY:-200}
    JITTER=${JITTER:-50}
    LOSS=${LOSS:-5}
    BANDWIDTH=${BANDWIDTH:-100}
    
    echo "启动弱网模拟..."
    echo "  延迟: ${LATENCY}ms (抖动: ${JITTER}ms)"
    echo "  丢包率: ${LOSS}%"
    echo "  带宽限制: ${BANDWIDTH}Kbps"
    
    dnctl -q flush
    
    dnctl pipe 1 config bw ${BANDWIDTH}Kbit/s delay ${LATENCY}ms ${JITTER}ms plr 0.0${LOSS}
    
    (cat <<EOF
dummynet-anchor "${ANCHOR_NAME}"
anchor "${ANCHOR_NAME}"
EOF
) | pfctl -q -f -
    
    (cat <<EOF
dummynet in quick proto tcp from any to any pipe 1
dummynet out quick proto tcp from any to any pipe 1
dummynet in quick proto udp from any to any pipe 1
dummynet out quick proto udp from any to any pipe 1
EOF
) | pfctl -q -a ${ANCHOR_NAME} -f -
    
    pfctl -q -e 2>/dev/null || true
    
    echo "弱网模拟已启动"
}

stop_weaknet() {
    check_root
    
    echo "停止弱网模拟..."
    
    pfctl -q -d 2>/dev/null || true
    pfctl -q -a ${ANCHOR_NAME} -F all 2>/dev/null || true
    dnctl -q flush 2>/dev/null || true
    
    echo "弱网模拟已停止，网络已恢复正常"
}

show_status() {
    echo "=== dnctl 管道状态 ==="
    dnctl show 2>/dev/null || echo "无活动管道"
    
    echo ""
    echo "=== pfctl 锚点规则 ==="
    pfctl -a ${ANCHOR_NAME} -s rules 2>/dev/null || echo "无活动规则"
}

if [ $# -lt 1 ]; then
    usage
fi

COMMAND=$1
shift

while [ $# -gt 0 ]; do
    case $1 in
        --latency)
            LATENCY=$2
            shift 2
            ;;
        --jitter)
            JITTER=$2
            shift 2
            ;;
        --loss)
            LOSS=$2
            shift 2
            ;;
        --bandwidth)
            BANDWIDTH=$2
            shift 2
            ;;
        --preset)
            get_preset $2
            shift 2
            ;;
        *)
            echo "未知参数: $1"
            usage
            ;;
    esac
done

case $COMMAND in
    start)
        start_weaknet
        ;;
    stop)
        stop_weaknet
        ;;
    status)
        show_status
        ;;
    *)
        echo "未知命令: $COMMAND"
        usage
        ;;
esac

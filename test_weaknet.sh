#!/bin/bash
# 弱网下载测试脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SIMULATOR="$SCRIPT_DIR/weaknet_simulator.sh"
VENV_ACTIVATE="$SCRIPT_DIR/.venv/bin/activate"
TEST_DIR="/tmp/weaknet_test"
TEST_URL="https://speed.cloudflare.com/__down?bytes=1048576"
OUTPUT_FILE="$TEST_DIR/test_file.bin"

activate_venv() {
    if [ -f "$VENV_ACTIVATE" ]; then
        source "$VENV_ACTIVATE"
    else
        echo "错误: 虚拟环境不存在，请先运行: pip install -e ."
        exit 1
    fi
}

cleanup() {
    echo ""
    echo "清理测试文件..."
    rm -rf "$TEST_DIR"
    echo "恢复网络环境..."
    sudo "$SIMULATOR" stop 2>/dev/null || true
}

trap cleanup EXIT

mkdir -p "$TEST_DIR"

echo "========================================"
echo "    弱网下载工具测试"
echo "========================================"
echo ""

echo "[1/4] 测试正常网络环境下的下载..."
echo "----------------------------------------"
activate_venv
time weaknet-dl -u "$TEST_URL" -o "$OUTPUT_FILE" --max-retries 3
rm -f "$OUTPUT_FILE"
echo ""

echo "[2/4] 启动弱网模拟 (poor 模式)..."
echo "----------------------------------------"
sudo "$SIMULATOR" start --preset poor
echo ""

echo "[3/4] 测试弱网环境下的下载..."
echo "----------------------------------------"
time weaknet-dl -u "$TEST_URL" -o "$OUTPUT_FILE" \
    --max-retries 10 \
    --connect-timeout 30 \
    --read-timeout 60 \
    --min-wait 1 \
    --max-wait 10
echo ""

echo "[4/4] 测试更恶劣的网络环境 (terrible 模式)..."
echo "----------------------------------------"
sudo "$SIMULATOR" stop
sudo "$SIMULATOR" start --preset terrible
rm -f "$OUTPUT_FILE"
time weaknet-dl -u "$TEST_URL" -o "$OUTPUT_FILE" \
    --max-retries 15 \
    --connect-timeout 60 \
    --read-timeout 120 \
    --min-wait 2 \
    --max-wait 30
echo ""

echo "========================================"
echo "    测试完成!"
echo "========================================"

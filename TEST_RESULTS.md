# 弱网下载工具测试结果

## 测试环境

- **操作系统**: macOS
- **工具**: weaknet-dl (基于 Tenacity + Requests)
- **弱网模拟**: 本地 HTTP 代理 + 限速/延迟/丢包

## 测试文件

- **URL**: https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf
- **大小**: 13 KB

## 测试结果对比

### 1. 正常网络

```bash
weaknet-dl -u <URL> -o test.pdf
```

| 指标 | 数值 |
|------|------|
| 耗时 | <1 秒 |
| 速度 | 7.49 MB/s |
| 重试次数 | 0 |
| 结果 | ✅ 成功 |

### 2. 轻微弱网（不稳定 WiFi）

| 参数 | 数值 |
|------|------|
| 延迟 | 100ms |
| 带宽 | 2 Mbps |
| 丢包 | 2% |

| 指标 | 数值 |
|------|------|
| 耗时 | ~2 秒 |
| 速度 | ~6 KB/s |
| 重试次数 | 0-1 |
| 结果 | ✅ 成功 |

### 3. 中等弱网（3G 差信号）

| 参数 | 数值 |
|------|------|
| 延迟 | 300ms |
| 带宽 | 8 KB/s |
| 丢包 | 15% |
| 连接失败 | 5% |

| 指标 | 数值 |
|------|------|
| 耗时 | 6-15 秒 |
| 速度 | 1-2 KB/s |
| 重试次数 | 0-2 |
| 结果 | ✅ 成功 |

### 4. 极端弱网（2G 边缘）

| 参数 | 数值 |
|------|------|
| 延迟 | 800ms |
| 带宽 | 3 KB/s |
| 丢包 | 35% |
| 连接失败 | 20% |

| 指标 | 数值 |
|------|------|
| 耗时 | 28+ 秒 |
| 速度 | 0.4-1 KB/s |
| 重试次数 | 5+ |
| 结果 | ⚠️ 可能失败（超过最大重试次数） |

## Tenacity 重试机制表现

### 重试触发条件

1. **ConnectionError** - 连接被拒绝/重置
2. **Timeout** - 请求超时
3. **ChunkedEncodingError** - 传输中断

### 重试策略

```python
retry(
    stop=stop_after_attempt(5),           # 最多5次重试
    wait=wait_exponential(multiplier=1,    # 指数退避
                          min=1,           # 最小1秒
                          max=60) +        # 最大60秒
         wait_random(0, 2),                # 随机抖动0-2秒
    retry=retry_if_exception_type((
        ConnectionError, Timeout, ChunkedEncodingError
    )),
)
```

### 重试间隔示例

| 重试次数 | 等待时间 |
|---------|---------|
| 1 | 1-3 秒 |
| 2 | 2-4 秒 |
| 3 | 4-6 秒 |
| 4 | 8-10 秒 |
| 5 | 16-18 秒 |

## 断点续传机制

### 工作原理

1. **检测已下载部分**: 检查本地文件大小
2. **发送 Range 请求**: `Range: bytes=<已下载大小>-`
3. **追加写入**: 从断点继续下载，不重复下载

### 代码实现

```python
# 检查部分下载
downloaded_size = output_path.stat().st_size if output_path.exists() else 0

if downloaded_size > 0:
    headers['Range'] = f'bytes={downloaded_size}-'
    mode = 'ab'  # 追加模式
    logger.info(f"Resuming download from byte {downloaded_size}")
```

## 关键发现

### 1. 重试与续传的区别

- **Tenacity 重试**: 在连接层自动重试整个请求
- **断点续传**: 在应用层从断点继续，避免重复下载

### 2. 最佳实践

```bash
# 弱网环境推荐参数
weaknet-dl -u <URL> -o file \
  --max-retries 20 \      # 增加重试次数
  --timeout 60 \          # 增加超时时间
  --min-wait 2 \          # 最小等待2秒
  --max-wait 120          # 最大等待2分钟
```

### 3. 失败场景

- 丢包率 > 30% 且连接失败率 > 15%
- 单次下载持续中断超过最大重试次数
- 服务器不支持 Range 请求（无法断点续传）

## 测试脚本

### 快速测试

```bash
# 正常网络
weaknet-dl -u https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf \
  -o /tmp/test.pdf -v
```

### 代理模拟弱网测试

```bash
# 启动代理（终端1）
python3 test_working_weaknet.py

# 或使用更极端的配置
python3 test_with_retry_log.py
```

### 自动化测试

```bash
# 运行完整测试套件
python3 test_extreme_weaknet.py
```

## 结论

weaknet-dl 在以下弱网条件下表现良好：

- ✅ 延迟 < 1000ms
- ✅ 丢包率 < 20%
- ✅ 连接失败率 < 10%
- ✅ 带宽 > 5 KB/s

在这些条件下，工具能够通过 Tenacity 的指数退避重试和断点续传机制，成功完成下载任务。

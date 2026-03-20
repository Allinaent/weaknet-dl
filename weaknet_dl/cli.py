"""
弱网下载器命令行接口
"""

import argparse
import sys
from typing import Optional

from .downloader import (
    DownloadConfig,
    WeakNetDownloader,
    DownloadError,
    FatalError,
)


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="weaknet-dl",
        description="弱网环境下的稳定下载工具，支持智能重试和断点续传",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s -u https://example.com/file.zip -o file.zip
  %(prog)s -u https://example.com/large.tar.gz -o large.tar.gz --max-retries 20
  %(prog)s -u https://example.com/data.bin -o data.bin --no-resume --timeout 120

更多信息请访问: https://github.com/example/weaknet-dl
        """,
    )

    parser.add_argument(
        "-u", "--url",
        required=True,
        help="要下载的文件URL"
    )

    parser.add_argument(
        "-o", "--output",
        required=True,
        help="输出文件路径"
    )

    parser.add_argument(
        "--max-retries",
        type=int,
        default=10,
        help="最大重试次数 (默认: 10)"
    )

    parser.add_argument(
        "--max-time",
        type=int,
        default=3600,
        help="最大下载时间(秒) (默认: 3600)"
    )

    parser.add_argument(
        "--connect-timeout",
        type=int,
        default=30,
        help="连接超时时间(秒) (默认: 30)"
    )

    parser.add_argument(
        "--read-timeout",
        type=int,
        default=60,
        help="读取超时时间(秒) (默认: 60)"
    )

    parser.add_argument(
        "--chunk-size",
        type=int,
        default=8192,
        help="下载块大小(字节) (默认: 8192)"
    )

    parser.add_argument(
        "--min-wait",
        type=float,
        default=1.0,
        help="重试最小等待时间(秒) (默认: 1.0)"
    )

    parser.add_argument(
        "--max-wait",
        type=float,
        default=30.0,
        help="重试最大等待时间(秒) (默认: 30.0)"
    )

    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="禁用断点续传"
    )

    parser.add_argument(
        "--no-verify-ssl",
        action="store_true",
        help="禁用SSL证书验证"
    )

    parser.add_argument(
        "--user-agent",
        default="weaknet-dl/1.0.0",
        help="自定义User-Agent (默认: weaknet-dl/1.0.0)"
    )

    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="静默模式，不显示进度条"
    )

    parser.add_argument(
        "-v", "--version",
        action="version",
        version="%(prog)s 1.0.0"
    )

    return parser


def build_config(args: argparse.Namespace) -> DownloadConfig:
    return DownloadConfig(
        max_retries=args.max_retries,
        max_time=args.max_time,
        connect_timeout=args.connect_timeout,
        read_timeout=args.read_timeout,
        chunk_size=args.chunk_size,
        min_wait=args.min_wait,
        max_wait=args.max_wait,
        resume_enabled=not args.no_resume,
        verify_ssl=not args.no_verify_ssl,
        user_agent=args.user_agent,
    )


def main(argv: Optional[list] = None) -> int:
    parser = create_parser()
    args = parser.parse_args(argv)

    config = build_config(args)

    try:
        with WeakNetDownloader(config) as downloader:
            output_path = downloader.download(
                url=args.url,
                output_path=args.output,
                show_progress=not args.quiet,
            )
            if not args.quiet:
                print(f"\n下载完成: {output_path}")
            return 0

    except FatalError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1

    except DownloadError as e:
        print(f"下载失败: {e}", file=sys.stderr)
        return 2

    except KeyboardInterrupt:
        print("\n用户取消下载", file=sys.stderr)
        return 130

    except Exception as e:
        print(f"未知错误: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())

"""Command-line interface for weaknet-dl."""

import argparse
import logging
import sys
from pathlib import Path

from .downloader import WeaknetDownloader, DownloadError


def setup_logging(verbose: bool = False):
    """Setup logging configuration."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%H:%M:%S',
    )


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser."""
    parser = argparse.ArgumentParser(
        prog='weaknet-dl',
        description='A robust file downloader for unstable network conditions',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  %(prog)s -u https://example.com/file.zip
  %(prog)s -u https://example.com/file.zip -o ./downloads/file.zip
  %(prog)s -u https://example.com/file.zip --max-retries 10 --timeout 60
        '''
    )
    
    # Required arguments
    parser.add_argument(
        '-u', '--url',
        required=True,
        help='URL of the file to download'
    )
    
    # Optional arguments
    parser.add_argument(
        '-o', '--output',
        help='Output file path (default: auto-detect from URL)'
    )
    
    parser.add_argument(
        '--overwrite',
        action='store_true',
        help='Overwrite existing files'
    )
    
    parser.add_argument(
        '--max-retries',
        type=int,
        default=5,
        metavar='N',
        help='Maximum retry attempts (default: 5)'
    )
    
    parser.add_argument(
        '--timeout',
        type=int,
        default=30,
        metavar='SEC',
        help='Request timeout in seconds (default: 30)'
    )
    
    parser.add_argument(
        '--chunk-size',
        type=int,
        default=8192,
        metavar='BYTES',
        help='Download chunk size in bytes (default: 8192)'
    )
    
    parser.add_argument(
        '--min-wait',
        type=int,
        default=1,
        metavar='SEC',
        help='Minimum wait time between retries (default: 1)'
    )
    
    parser.add_argument(
        '--max-wait',
        type=int,
        default=60,
        metavar='SEC',
        help='Maximum wait time between retries (default: 60)'
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Enable verbose output'
    )
    
    parser.add_argument(
        '--version',
        action='version',
        version='%(prog)s 0.1.0'
    )
    
    return parser


def main(args=None):
    """Main entry point."""
    parser = create_parser()
    parsed_args = parser.parse_args(args)
    
    # Setup logging
    setup_logging(parsed_args.verbose)
    logger = logging.getLogger(__name__)
    
    # Validate URL
    url = parsed_args.url
    if not url.startswith(('http://', 'https://')):
        print(f"Error: Invalid URL '{url}'. URL must start with http:// or https://", file=sys.stderr)
        return 1
    
    # Create downloader
    try:
        with WeaknetDownloader(
            max_retries=parsed_args.max_retries,
            chunk_size=parsed_args.chunk_size,
            timeout=parsed_args.timeout,
            min_wait=parsed_args.min_wait,
            max_wait=parsed_args.max_wait,
        ) as downloader:
            
            logger.info(f"Starting download from: {url}")
            
            output_path = downloader.download(
                url=url,
                output_path=parsed_args.output,
                overwrite=parsed_args.overwrite,
            )
            
            print(f"\n✓ Download complete: {output_path}")
            
            # Show file info
            if output_path.exists():
                size = output_path.stat().st_size
                if size < 1024:
                    size_str = f"{size} B"
                elif size < 1024 * 1024:
                    size_str = f"{size / 1024:.2f} KB"
                else:
                    size_str = f"{size / (1024 * 1024):.2f} MB"
                print(f"  File size: {size_str}")
            
            return 0
            
    except DownloadError as e:
        print(f"\n✗ Download failed: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n✗ Download cancelled by user", file=sys.stderr)
        return 130
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}", file=sys.stderr)
        if parsed_args.verbose:
            import traceback
            traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())

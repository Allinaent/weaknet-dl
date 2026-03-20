import argparse
import os
import sys
from weaknet_dl.downloader import WeakNetDownloader, DownloadError

def main():
    """Main entry point for the weaknet-dl command line tool."""
    parser = argparse.ArgumentParser(
        description="A robust download tool for weak network environments",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  weaknet-dl -u https://example.com/file.zip -o output.zip
  weaknet-dl -u https://example.com/file.zip -o output.zip -r 15 -t 60
  weaknet-dl -u https://example.com/file.zip -o output.zip --no-resume
        """
    )
    
    parser.add_argument(
        "-u", "--url",
        required=True,
        help="URL of the file to download"
    )
    
    parser.add_argument(
        "-o", "--output",
        required=True,
        help="Output file path"
    )
    
    parser.add_argument(
        "-r", "--retries",
        type=int,
        default=10,
        help="Maximum number of retry attempts (default: 10)"
    )
    
    parser.add_argument(
        "-t", "--timeout",
        type=int,
        default=30,
        help="Timeout for each request in seconds (default: 30)"
    )
    
    parser.add_argument(
        "-c", "--chunk-size",
        type=int,
        default=1024*1024,
        help="Chunk size in bytes for downloading (default: 1MB)"
    )
    
    parser.add_argument(
        "--no-resume",
        action="store_false",
        dest="resume",
        help="Disable resume capability (start download from beginning)"
    )
    
    parser.add_argument(
        "-v", "--version",
        action="version",
        version=f"weaknet-dl 0.1.0",
        help="Show version information"
    )
    
    args = parser.parse_args()
    
    # Validate output directory
    output_dir = os.path.dirname(os.path.abspath(args.output))
    if output_dir and not os.path.exists(output_dir):
        print(f"Error: Output directory '{output_dir}' does not exist", file=sys.stderr)
        sys.exit(1)
    
    try:
        downloader = WeakNetDownloader(
            url=args.url,
            output_path=args.output,
            max_retries=args.retries,
            timeout=args.timeout,
            chunk_size=args.chunk_size,
            resume=args.resume
        )
        
        downloader.download()
        
    except DownloadError as e:
        print(f"Download failed: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nDownload interrupted by user", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()

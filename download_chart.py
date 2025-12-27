#!/usr/bin/env python3
"""
StockCharts Chart Image Downloader

Downloads the underlying chart image from any StockCharts URL.
Supports batch processing from input files.
Designed to work with Azure Document Intelligence OCR.

Usage:
    # Single URL
    python3 download_chart.py --url "https://stockcharts.com/sc3/ui/?s=%24NYAD&id=p79195811454&a=676360146"

    # Batch processing from file
    python3 download_chart.py --input urls.txt --output-dir charts_output
"""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Tuple
from urllib.parse import urlparse, parse_qs, urlencode

import requests


class StockChartsImageDownloader:
    """Downloads chart images from StockCharts URLs."""

    USER_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    DEFAULT_TIMEOUT = 30

    # Default chart parameters (can be overridden)
    DEFAULT_CHART_PARAMS = {
        'p': 'D',    # Period (D=Daily)
        'b': '7',    # Bars
        'g': '0',    # Grid
    }

    def __init__(self, timeout: int = DEFAULT_TIMEOUT, verbose: bool = False):
        """Initialize the downloader.

        Args:
            timeout: Request timeout in seconds
            verbose: Enable verbose output
        """
        self.timeout = timeout
        self.verbose = verbose
        self.session = self._setup_session()

    def _setup_session(self) -> requests.Session:
        """Setup HTTP session with proper headers."""
        session = requests.Session()
        session.headers.update({
            'User-Agent': self.USER_AGENT,
            'Referer': 'https://stockcharts.com/',
            'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'DNT': '1',
            'Connection': 'keep-alive',
        })
        return session

    def _log(self, message: str) -> None:
        """Log message if verbose mode is enabled."""
        if self.verbose:
            print(f"[DEBUG] {message}")

    def parse_stockcharts_url(self, url: str) -> dict:
        """Parse a StockCharts URL and extract parameters.

        Args:
            url: StockCharts URL (e.g., https://stockcharts.com/sc3/ui/?s=$NYAD&id=p123...)

        Returns:
            Dictionary with parsed parameters

        Raises:
            ValueError: If URL is invalid or missing required parameters
        """
        parsed = urlparse(url)

        # Validate domain
        if 'stockcharts.com' not in parsed.netloc:
            raise ValueError(f"Invalid StockCharts URL: {url}")

        # Parse query parameters
        params = parse_qs(parsed.query)

        # Extract required parameters
        symbol = params.get('s', [''])[0]

        if not symbol:
            raise ValueError("URL missing required parameter: s (symbol)")

        # Extract optional parameters
        chart_id = params.get('id', ['p00000000000'])[0]  # Use default if not provided
        a_param = params.get('a', [''])[0]

        result = {
            'symbol': symbol,
            'id': chart_id,
            'a': a_param,
        }

        self._log(f"Parsed URL parameters: {result}")
        return result

    def build_chart_image_url(self, url_params: dict, custom_params: Optional[dict] = None) -> str:
        """Build the chart image URL from parsed parameters.

        Args:
            url_params: Parsed URL parameters from parse_stockcharts_url()
            custom_params: Optional custom chart parameters to override defaults

        Returns:
            Complete chart image URL
        """
        # Start with default parameters
        chart_params = self.DEFAULT_CHART_PARAMS.copy()

        # Add custom parameters if provided
        if custom_params:
            chart_params.update(custom_params)

        # Add required parameters
        chart_params['s'] = url_params['symbol']
        chart_params['i'] = url_params['id']

        # Add optional 'a' parameter if present
        if url_params.get('a'):
            chart_params['a'] = url_params['a']

        # Add timestamp to prevent caching
        chart_params['r'] = str(int(time.time() * 1000))

        # Build URL
        base_url = 'https://stockcharts.com/c-sc/sc'
        chart_url = f"{base_url}?{urlencode(chart_params)}"

        self._log(f"Built chart URL: {chart_url}")
        return chart_url

    def download_chart_image(self, chart_url: str, output_path: Optional[str] = None) -> str:
        """Download the chart image.

        Args:
            chart_url: Chart image URL
            output_path: Optional output file path. If not provided, auto-generates a name.

        Returns:
            Path to the downloaded image file

        Raises:
            requests.RequestException: If download fails
        """
        # Generate output path if not provided
        if not output_path:
            timestamp = int(time.time())
            output_path = f"stockcharts_{timestamp}.png"

        self._log(f"Downloading chart image to: {output_path}")

        # Download the image
        response = self.session.get(chart_url, timeout=self.timeout)
        response.raise_for_status()

        # Verify it's an image
        content_type = response.headers.get('Content-Type', '')
        if 'image' not in content_type.lower():
            raise ValueError(f"URL did not return an image (Content-Type: {content_type})")

        # Save to file
        output_file = Path(output_path)
        output_file.write_bytes(response.content)

        file_size = len(response.content)
        self._log(f"Downloaded {file_size:,} bytes")

        return str(output_file.absolute())

    def download_from_url(self, stockcharts_url: str, output_path: Optional[str] = None,
                         custom_params: Optional[dict] = None) -> str:
        """Complete workflow: parse URL, build chart URL, and download image.

        Args:
            stockcharts_url: Original StockCharts page URL
            output_path: Optional output file path
            custom_params: Optional custom chart parameters

        Returns:
            Path to the downloaded image file
        """
        # Parse the StockCharts URL
        url_params = self.parse_stockcharts_url(stockcharts_url)

        # Build the chart image URL
        chart_url = self.build_chart_image_url(url_params, custom_params)

        # Print chart URL for debugging
        print(f"    📊 Chart URL: {chart_url}")

        # Download the image
        return self.download_chart_image(chart_url, output_path)

    def batch_download_from_file(self, input_file: str, output_dir: Optional[str] = None,
                                 custom_params: Optional[dict] = None) -> Tuple[List[str], List[Tuple[str, str]]]:
        """Download chart images from URLs listed in a file.

        Args:
            input_file: Path to file containing URLs (one per line or CSV format: filename, url)
            output_dir: Directory to save downloaded images. If not provided, creates timestamped folder.
            custom_params: Optional custom chart parameters

        Returns:
            Tuple of (successful_downloads, failed_downloads)
            - successful_downloads: List of paths to downloaded files
            - failed_downloads: List of (url, error_message) tuples

        File Format:
            - Simple format: URL only (one per line)
            - CSV format: filename, URL (custom filename with auto .png extension)
            - Lines starting with # are ignored as comments
        """
        # Read URLs from file
        input_path = Path(input_file)
        if not input_path.exists():
            raise FileNotFoundError(f"Input file not found: {input_file}")

        entries = []  # List of (filename, url) tuples
        with open(input_path, 'r') as f:
            for line in f:
                line = line.strip()
                # Skip empty lines and comments
                if not line or line.startswith('#'):
                    continue

                # Check if line contains comma (CSV format: filename, url)
                if ',' in line:
                    parts = line.split(',', 1)  # Split only on first comma
                    if len(parts) == 2:
                        custom_filename = parts[0].strip()
                        url = parts[1].strip()
                        # Auto-add .png extension if not present
                        if not custom_filename.lower().endswith('.png'):
                            custom_filename = f"{custom_filename}.png"
                        entries.append((custom_filename, url))
                    else:
                        entries.append((None, line))  # Fallback to URL only
                else:
                    # Simple format: URL only
                    entries.append((None, line))

        if not entries:
            raise ValueError(f"No URLs found in input file: {input_file}")

        # Create output directory
        if not output_dir:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_dir = f"results/{timestamp}"

        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        print(f"\n📂 Output directory: {output_path.absolute()}")
        print(f"📋 Processing {len(entries)} URL(s)...\n")

        successful = []
        failed = []

        for idx, (custom_filename, url) in enumerate(entries, 1):
            try:
                print(f"\n[{idx}/{len(entries)}] Processing URL:")
                print(f"    🔗 Source: {url}")

                # Determine filename
                if custom_filename:
                    # Use custom filename from CSV
                    filename = custom_filename
                else:
                    # Auto-generate filename from URL parameters
                    url_params = self.parse_stockcharts_url(url)
                    symbol = url_params['symbol'].replace('$', '').replace('%24', '')
                    chart_id = url_params['id']
                    filename = f"{symbol}_{chart_id}_{int(time.time())}.png"

                output_file = output_path / filename

                # Download
                downloaded_path = self.download_from_url(url, str(output_file), custom_params)
                successful.append(downloaded_path)

                print(f"    ✅ Saved: {filename}")

            except Exception as e:
                error_msg = str(e)
                failed.append((url, error_msg))
                print(f"    ❌ Failed: {error_msg}")

        return successful, failed


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description='Download chart images from StockCharts URLs',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Single URL download
    python3 download_chart.py --url "https://stockcharts.com/sc3/ui/?s=%24NYAD&id=p79195811454&a=676360146"

    # Single URL with custom output filename
    python3 download_chart.py --url "https://stockcharts.com/sc3/ui/?s=%24NYAD&id=p31638690784" --output nyad_chart.png

    # Batch processing from file
    python3 download_chart.py --input urls.txt

    # Batch processing with custom output directory
    python3 download_chart.py --input urls.txt --output-dir results/my_charts

    # Batch processing with custom chart parameters
    python3 download_chart.py --input urls.txt --param p W --param b 52

Input File Format:
    Two formats supported:
    1. Simple format: URL only (one per line)
    2. CSV format: filename, URL (custom filename, auto-adds .png)

    Lines starting with # are ignored as comments.

    Example:
        # My StockCharts URLs
        NYMOT, https://stockcharts.com/sc3/ui/?s=%24NYMOT&a=676360146
        NYAD only, https://stockcharts.com/sc3/ui/?s=%24NYAD&id=p31638690784
        NYAD with EMA(19) and EMA(39), https://stockcharts.com/sc3/ui/?s=%24NYAD&id=p123

Chart Parameters (can be customized with --param):
    p: Period (D=Daily, W=Weekly, M=Monthly)
    b: Number of bars to display
    g: Grid (0=off, 1=on)
        """
    )

    # Mode selection (mutually exclusive)
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument('--url', '-u',
                           help='Single StockCharts URL to download')
    mode_group.add_argument('--input', '-i',
                           help='Input file containing URLs (one per line)')

    # Output options
    parser.add_argument('--output', '-o',
                       help='Output file path (single URL mode only)')
    parser.add_argument('--output-dir', '-d',
                       help='Output directory (batch mode only, default: auto-generated timestamped folder)')

    # Chart customization
    parser.add_argument('--param', '-p', action='append', nargs=2, metavar=('KEY', 'VALUE'),
                       help='Custom chart parameter (can be used multiple times)')

    # Options
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Show detailed debug output')
    parser.add_argument('--timeout', '-t', type=int, default=StockChartsImageDownloader.DEFAULT_TIMEOUT,
                       help=f'Request timeout in seconds (default: {StockChartsImageDownloader.DEFAULT_TIMEOUT})')

    args = parser.parse_args()

    # Parse custom parameters
    custom_params = {}
    if args.param:
        custom_params = dict(args.param)

    # Initialize downloader
    downloader = StockChartsImageDownloader(timeout=args.timeout, verbose=args.verbose)

    try:
        print("=" * 70)
        print("StockCharts Chart Image Downloader")
        print("=" * 70)

        # Single URL mode
        if args.url:
            if args.output_dir:
                print("⚠️  Warning: --output-dir is ignored in single URL mode")

            print(f"Source URL: {args.url}")

            # Download the image
            output_file = downloader.download_from_url(
                args.url,
                args.output,
                custom_params if custom_params else None
            )

            print(f"\n✅ SUCCESS: Chart image downloaded to:")
            print(f"   {output_file}")
            return 0

        # Batch mode
        elif args.input:
            if args.output:
                print("⚠️  Warning: --output is ignored in batch mode")

            successful, failed = downloader.batch_download_from_file(
                args.input,
                args.output_dir,
                custom_params if custom_params else None
            )

            # Summary
            print("\n" + "=" * 70)
            print("BATCH DOWNLOAD SUMMARY")
            print("=" * 70)
            print(f"✅ Successful: {len(successful)}")
            print(f"❌ Failed:     {len(failed)}")

            if failed:
                print("\nFailed downloads:")
                for url, error in failed:
                    print(f"  • {url[:60]}...")
                    print(f"    Error: {error}")

            if successful:
                print(f"\n✅ SUCCESS: Downloaded {len(successful)} chart image(s)")
                return 0
            else:
                print(f"\n❌ FAILED: No images were downloaded successfully")
                return 1

    except ValueError as e:
        print(f"\n❌ ERROR: {e}")
        return 1
    except requests.RequestException as e:
        print(f"\n❌ NETWORK ERROR: {e}")
        return 1
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())

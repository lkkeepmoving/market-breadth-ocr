#!/usr/bin/env python3
"""
High-Reliability StockCharts OCR Scraper
Uses multiple OCR engines and preprocessing for maximum accuracy

Usage:
    python3 stockcharts_scraper_reliable.py --symbol NYAD
    python3 stockcharts_scraper_reliable.py --symbol NAAD
"""

import argparse
import os
import re
import sys
import tempfile
from collections import Counter
from typing import List, Optional, Tuple, Dict, Any
from urllib.parse import urlencode, urljoin

import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
import numpy as np

# OCR Engines
import pytesseract
try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False

try:
    from paddleocr import PaddleOCR
    PADDLEOCR_AVAILABLE = True
except ImportError:
    PADDLEOCR_AVAILABLE = False


# Constants
DEFAULT_TIMEOUT = 30
USER_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
BASE_URL = "https://stockcharts.com/h-sc/ui"
DEFAULT_PARAMS = {
    'p': 'D', 'b': '7', 'g': '0',
    'id': 'p85932090941', 'a': '269536931', 'r': '1356988897555'
}


class OCRResult:
    """Represents a single OCR result."""
    def __init__(self, engine: str, preprocessing: str, raw_text: str, close_price: Optional[str]):
        self.engine = engine
        self.preprocessing = preprocessing
        self.raw_text = raw_text
        self.close_price = close_price

    def __repr__(self):
        return f"OCRResult(engine={self.engine}, preprocessing={self.preprocessing}, close_price={self.close_price})"


class ReliableStockChartsScraper:
    """High-reliability StockCharts scraper using multiple OCR engines."""

    def __init__(self, verbose: bool = False, timeout: int = DEFAULT_TIMEOUT):
        self.verbose = verbose
        self.timeout = timeout
        self.session = self._setup_session()
        self.ocr_engines = self._initialize_ocr_engines()

    def _setup_session(self) -> requests.Session:
        """Setup HTTP session with proper headers."""
        session = requests.Session()
        session.headers.update({
            'User-Agent': USER_AGENT,
            'Referer': 'https://stockcharts.com/',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'DNT': '1',
            'Connection': 'keep-alive',
        })
        return session

    def _initialize_ocr_engines(self) -> Dict[str, Any]:
        """Initialize available OCR engines."""
        engines = {'tesseract': True}  # Always available

        if EASYOCR_AVAILABLE:
            try:
                engines['easyocr'] = easyocr.Reader(['en'], gpu=False, verbose=False)
                self._log("EasyOCR initialized successfully")
            except Exception as e:
                self._log(f"EasyOCR initialization failed: {e}")
                engines['easyocr'] = False
        else:
            engines['easyocr'] = False

        if PADDLEOCR_AVAILABLE:
            try:
                engines['paddleocr'] = PaddleOCR(use_angle_cls=True, lang='en', show_log=False)
                self._log("PaddleOCR initialized successfully")
            except Exception as e:
                self._log(f"PaddleOCR initialization failed: {e}")
                engines['paddleocr'] = False
        else:
            engines['paddleocr'] = False

        available = [name for name, engine in engines.items() if engine]
        print(f"Available OCR engines: {', '.join(available)}")
        return engines

    def _log(self, message: str) -> None:
        """Log message if verbose mode is enabled."""
        if self.verbose:
            print(f"[DEBUG] {message}")

    def build_url(self, symbol: str) -> str:
        """Build StockCharts URL for a given symbol."""
        if not symbol or not symbol.strip():
            raise ValueError("Symbol cannot be empty")

        symbol = symbol.strip().upper()
        if not re.match(r'^[A-Z]{2,10}$', symbol):
            raise ValueError(f"Invalid symbol format: {symbol}")

        params = DEFAULT_PARAMS.copy()
        params['s'] = f'${symbol}'
        return f"{BASE_URL}?{urlencode(params)}"

    def find_chart_image_url(self, page_content: str, base_url: str) -> Optional[str]:
        """Find chart image URL from page content."""
        soup = BeautifulSoup(page_content, 'html.parser')
        for img in soup.find_all('img'):
            src = img.get('src', '')
            if 'c-sc/sc?' in src:
                return urljoin(base_url, src)
        return None

    def create_image_variations(self, image: Image.Image) -> Dict[str, Image.Image]:
        """Create multiple preprocessed versions of the image for OCR."""
        variations = {}

        # 1. Original image
        variations['original'] = image.copy()

        # 2. High contrast version
        contrast_img = image.copy()
        if contrast_img.mode != 'L':
            contrast_img = contrast_img.convert('L')
        enhancer = ImageEnhance.Contrast(contrast_img)
        variations['high_contrast'] = enhancer.enhance(3.0)

        # 3. Scaled up version (2x)
        width, height = image.size
        variations['scaled_2x'] = image.resize((width * 2, height * 2), Image.LANCZOS)

        # 4. Inverted version (good for some OCR engines)
        inverted = image.copy()
        if inverted.mode != 'L':
            inverted = inverted.convert('L')
        variations['inverted'] = ImageOps.invert(inverted)

        self._log(f"Created {len(variations)} image variations")
        return variations

    def extract_ohlc_with_tesseract(self, image: Image.Image, preprocessing: str) -> Optional[str]:
        """Extract Close price using Tesseract OCR."""
        try:
            # Optimized config for financial data
            config = '--psm 6 -c tessedit_char_whitelist=0123456789.,:-+ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz '
            text = pytesseract.image_to_string(image, config=config)
            return self._extract_close_from_text(text)
        except Exception as e:
            self._log(f"Tesseract OCR failed ({preprocessing}): {e}")
            return None

    def extract_ohlc_with_easyocr(self, image: Image.Image, preprocessing: str) -> Optional[str]:
        """Extract Close price using EasyOCR."""
        if not self.ocr_engines.get('easyocr'):
            return None

        try:
            # Convert PIL image to numpy array for EasyOCR
            img_array = np.array(image)
            results = self.ocr_engines['easyocr'].readtext(img_array, detail=0)
            text = ' '.join(results)
            return self._extract_close_from_text(text)
        except Exception as e:
            self._log(f"EasyOCR failed ({preprocessing}): {e}")
            return None

    def extract_ohlc_with_paddleocr(self, image: Image.Image, preprocessing: str) -> Optional[str]:
        """Extract Close price using PaddleOCR."""
        if not self.ocr_engines.get('paddleocr'):
            return None

        try:
            # Convert PIL image to numpy array for PaddleOCR
            img_array = np.array(image)
            results = self.ocr_engines['paddleocr'].ocr(img_array, cls=True)

            # Extract text from PaddleOCR results
            text_parts = []
            if results and results[0]:
                for line in results[0]:
                    if line and len(line) > 1:
                        text_parts.append(line[1][0])

            text = ' '.join(text_parts)
            return self._extract_close_from_text(text)
        except Exception as e:
            self._log(f"PaddleOCR failed ({preprocessing}): {e}")
            return None

    def _extract_close_from_text(self, text: str) -> Optional[str]:
        """Extract Close price from OCR text using multiple patterns."""
        if not text.strip():
            return None

        patterns = [
            # OHLC patterns
            r'Open\s+([0-9.,-]+)\s+High\s+([0-9.,-]+)\s+Low\s+([0-9.,-]+)\s+Close\s+([-+]?[0-9.,-]+)',
            r'Open\s*([0-9.,-]+).*?High\s*([0-9.,-]+).*?Low\s*([0-9.,-]+).*?Close\s*([-+]?[0-9.,-]+)',

            # Close-only patterns
            r'Close\s*([-+]?[0-9]+\.?[0-9]*)',
            r'Close\s*[-:]\s*([-+]?[0-9]+\.?[0-9]*)',
            r'Close\s*[-−—–]\s*([0-9]+\.?[0-9]*)',
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                groups = match.groups()
                if len(groups) >= 4:  # OHLC pattern
                    close_price = groups[3]
                else:  # Close-only pattern
                    close_price = groups[0]
                    # Handle negative signs that might be separate
                    if '[-−—–]' in pattern and not close_price.startswith('-'):
                        close_price = '-' + close_price

                return close_price.replace(',', '').strip()

        return None

    def run_all_ocr_engines(self, image_variations: Dict[str, Image.Image]) -> List[OCRResult]:
        """Run all available OCR engines on all image variations."""
        results = []

        for preprocessing, image in image_variations.items():
            self._log(f"Processing {preprocessing} image...")

            # Tesseract
            close_price = self.extract_ohlc_with_tesseract(image, preprocessing)
            results.append(OCRResult('tesseract', preprocessing, '', close_price))

            # EasyOCR
            close_price = self.extract_ohlc_with_easyocr(image, preprocessing)
            results.append(OCRResult('easyocr', preprocessing, '', close_price))

            # PaddleOCR
            close_price = self.extract_ohlc_with_paddleocr(image, preprocessing)
            results.append(OCRResult('paddleocr', preprocessing, '', close_price))

        return results

    def analyze_consensus(self, results: List[OCRResult]) -> Tuple[Optional[str], Dict[str, int]]:
        """Analyze OCR results and return consensus value."""
        # Filter out None results
        valid_results = [r.close_price for r in results if r.close_price is not None]

        if not valid_results:
            return None, {}

        # Count occurrences
        counter = Counter(valid_results)

        # Return most common result
        most_common = counter.most_common(1)[0]
        return most_common[0], dict(counter)

    def scrape_close_price(self, url: str) -> Optional[str]:
        """Main method to scrape close price with high reliability."""
        try:
            print(f"Fetching: {url}")
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()

            # Find chart image URL
            chart_url = self.find_chart_image_url(response.content.decode('utf-8'), url)
            if not chart_url:
                print("❌ Could not find chart image URL")
                return None

            print(f"Chart image: {chart_url}")

            # Download chart image
            img_response = self.session.get(chart_url, timeout=self.timeout)
            img_response.raise_for_status()

            if len(img_response.content) == 0:
                print("❌ Downloaded image is empty")
                return None

            print("🔍 Running multi-engine OCR analysis...")

            # Use temporary file
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as temp_file:
                temp_file.write(img_response.content)
                temp_filename = temp_file.name

            try:
                # Load image and create variations
                image = Image.open(temp_filename)
                self._log(f"Image size: {image.size}")

                image_variations = self.create_image_variations(image)

                # Run all OCR engines on all variations
                ocr_results = self.run_all_ocr_engines(image_variations)

                # Print detailed results for debugging
                print("\n=== OCR Results Debug ===")
                for result in ocr_results:
                    if result.close_price:
                        print(f"{result.engine:10} ({result.preprocessing:12}): {result.close_price}")
                    else:
                        print(f"{result.engine:10} ({result.preprocessing:12}): [FAILED]")

                # Analyze consensus
                consensus_value, vote_counts = self.analyze_consensus(ocr_results)

                if consensus_value:
                    total_valid = sum(vote_counts.values())
                    winning_votes = vote_counts[consensus_value]

                    print(f"\n=== Consensus Analysis ===")
                    for value, count in vote_counts.items():
                        percentage = (count / total_valid) * 100
                        marker = "👑" if value == consensus_value else "  "
                        print(f"{marker} {value}: {count}/{total_valid} votes ({percentage:.1f}%)")

                    print(f"\n✅ CONSENSUS: {consensus_value} ({winning_votes}/{total_valid} votes)")
                    return consensus_value
                else:
                    print("\n❌ No consensus could be reached")
                    return None

            finally:
                # Clean up
                if os.path.exists(temp_filename):
                    os.remove(temp_filename)

        except Exception as e:
            print(f"❌ Error: {e}")
            return None


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description='High-reliability StockCharts Close price extractor using multiple OCR engines',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python3 stockcharts_scraper_reliable.py --symbol NYAD
    python3 stockcharts_scraper_reliable.py --symbol NAAD --verbose
        """
    )

    parser.add_argument('--symbol', '-s', required=True,
                       help='Stock symbol (e.g., NYAD, NAAD)')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Show detailed debug output')
    parser.add_argument('--timeout', '-t', type=int, default=DEFAULT_TIMEOUT,
                       help=f'Request timeout in seconds (default: {DEFAULT_TIMEOUT})')

    args = parser.parse_args()

    # Initialize scraper
    scraper = ReliableStockChartsScraper(verbose=args.verbose, timeout=args.timeout)

    try:
        url = scraper.build_url(args.symbol)
        symbol_name = args.symbol.upper()

        print("=" * 70)
        print(f"High-Reliability StockCharts Scraper - Symbol: ${symbol_name}")
        print("=" * 70)

        # Extract close price
        close_price = scraper.scrape_close_price(url)

        if close_price:
            print(f"\n🎯 FINAL RESULT: ${symbol_name} Close Price = ${close_price}")
            return 0
        else:
            print(f"\n❌ FAILED: Could not extract Close price for ${symbol_name}")
            return 1

    except Exception as e:
        print(f"❌ ERROR: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
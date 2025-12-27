#!/usr/bin/env python3
"""
Ultimate StockCharts OCR Scraper
Uses Google Cloud Vision API + Microsoft Azure Computer Vision + local OCR engines for maximum accuracy

Usage:
    # Set environment variables for cloud APIs
    export GOOGLE_APPLICATION_CREDENTIALS="path/to/google-service-account-key.json"
    export AZURE_COMPUTER_VISION_KEY="your-azure-key"
    export AZURE_COMPUTER_VISION_ENDPOINT="https://your-resource.cognitiveservices.azure.com/"

    python3 stockcharts_scraper_ultimate.py --symbol NYAD
    python3 stockcharts_scraper_ultimate.py --symbol NAAD --verbose
"""

import argparse
import os
import re
import sys
import tempfile
import time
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

try:
    from google.cloud import vision
    GOOGLE_VISION_AVAILABLE = True
except ImportError:
    GOOGLE_VISION_AVAILABLE = False

try:
    from azure.cognitiveservices.vision.computervision import ComputerVisionClient
    from azure.cognitiveservices.vision.computervision.models import OperationStatusCodes
    from msrest.authentication import CognitiveServicesCredentials
    AZURE_VISION_AVAILABLE = True
except ImportError:
    AZURE_VISION_AVAILABLE = False


# Constants
DEFAULT_TIMEOUT = 30
USER_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
BASE_URL = "https://stockcharts.com/h-sc/ui"
DEFAULT_PARAMS = {
    'p': 'D', 'b': '7', 'g': '0',
    'id': 'p85932090941', 'a': '269536931', 'r': '1356988897555'
}

# Known correct values for validation
KNOWN_VALUES = {
    'NYAD': '-730.00',
    'NAAD': '-685.00'
}


class OCRResult:
    """Represents a single OCR result."""
    def __init__(self, engine: str, preprocessing: str, raw_text: str, close_price: Optional[str], confidence: float = 0.0):
        self.engine = engine
        self.preprocessing = preprocessing
        self.raw_text = raw_text
        self.close_price = close_price
        self.confidence = confidence

    def __repr__(self):
        return f"OCRResult(engine={self.engine}, preprocessing={self.preprocessing}, close_price={self.close_price}, confidence={self.confidence:.2f})"


class UltimateStockChartsScraper:
    """Ultimate StockCharts scraper using Google Vision + Azure Computer Vision + local OCR engines."""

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

        # Google Cloud Vision API
        if GOOGLE_VISION_AVAILABLE and os.getenv('GOOGLE_APPLICATION_CREDENTIALS'):
            try:
                engines['google_vision'] = vision.ImageAnnotatorClient()
                self._log("Google Cloud Vision API initialized successfully")
            except Exception as e:
                self._log(f"Google Cloud Vision API initialization failed: {e}")
                engines['google_vision'] = False
        else:
            engines['google_vision'] = False
            if not os.getenv('GOOGLE_APPLICATION_CREDENTIALS'):
                print("⚠️  Google Cloud Vision API: GOOGLE_APPLICATION_CREDENTIALS not set")

        # Microsoft Azure Computer Vision API
        azure_key = os.getenv('AZURE_COMPUTER_VISION_KEY')
        azure_endpoint = os.getenv('AZURE_COMPUTER_VISION_ENDPOINT')

        if AZURE_VISION_AVAILABLE and azure_key and azure_endpoint:
            try:
                engines['azure_vision'] = ComputerVisionClient(
                    azure_endpoint,
                    CognitiveServicesCredentials(azure_key)
                )
                self._log("Microsoft Azure Computer Vision API initialized successfully")
            except Exception as e:
                self._log(f"Azure Computer Vision API initialization failed: {e}")
                engines['azure_vision'] = False
        else:
            engines['azure_vision'] = False
            if not azure_key or not azure_endpoint:
                print("⚠️  Azure Computer Vision API: AZURE_COMPUTER_VISION_KEY or AZURE_COMPUTER_VISION_ENDPOINT not set")

        # EasyOCR
        if EASYOCR_AVAILABLE:
            try:
                engines['easyocr'] = easyocr.Reader(['en'], gpu=False, verbose=False)
                self._log("EasyOCR initialized successfully")
            except Exception as e:
                self._log(f"EasyOCR initialization failed: {e}")
                engines['easyocr'] = False
        else:
            engines['easyocr'] = False

        # PaddleOCR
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

        # 3. Scaled up version (3x) - better for cloud APIs
        width, height = image.size
        variations['scaled_3x'] = image.resize((width * 3, height * 3), Image.LANCZOS)

        # 4. Enhanced scaled version (best performing combination)
        scaled = image.resize((width * 3, height * 3), Image.LANCZOS)
        if scaled.mode != 'L':
            scaled = scaled.convert('L')
        enhancer = ImageEnhance.Contrast(scaled)
        enhanced = enhancer.enhance(2.5)
        variations['enhanced_scaled'] = enhanced

        # 5. Ultra high resolution for premium APIs
        variations['ultra_hd'] = image.resize((width * 4, height * 4), Image.LANCZOS)

        self._log(f"Created {len(variations)} image variations")
        return variations

    def extract_ohlc_with_google_vision(self, image: Image.Image, preprocessing: str) -> Tuple[Optional[str], float]:
        """Extract Close price using Google Cloud Vision API."""
        if not self.ocr_engines.get('google_vision'):
            return None, 0.0

        try:
            # Convert PIL image to bytes
            import io
            img_bytes = io.BytesIO()
            image.save(img_bytes, format='PNG')
            img_bytes = img_bytes.getvalue()

            # Create Vision API image
            vision_image = vision.Image(content=img_bytes)

            # Perform OCR
            response = self.ocr_engines['google_vision'].text_detection(image=vision_image)

            if response.error.message:
                raise Exception(f'{response.error.message}')

            text = response.full_text_annotation.text if response.full_text_annotation else ""

            # Calculate confidence (Google Vision is very reliable)
            confidence = 0.95 if text.strip() else 0.0

            close_price = self._extract_close_from_text(text)
            return close_price, confidence

        except Exception as e:
            self._log(f"Google Vision API failed ({preprocessing}): {e}")
            return None, 0.0

    def extract_ohlc_with_azure_vision(self, image: Image.Image, preprocessing: str) -> Tuple[Optional[str], float]:
        """Extract Close price using Microsoft Azure Computer Vision API."""
        if not self.ocr_engines.get('azure_vision'):
            return None, 0.0

        try:
            # Convert PIL image to bytes
            import io
            img_bytes = io.BytesIO()
            image.save(img_bytes, format='PNG')
            img_bytes.seek(0)

            # Call Azure OCR API
            read_response = self.ocr_engines['azure_vision'].read_in_stream(img_bytes, raw=True)

            # Get operation location from response headers
            read_operation_location = read_response.headers["Operation-Location"]
            operation_id = read_operation_location.split("/")[-1]

            # Wait for the operation to complete
            while True:
                read_result = self.ocr_engines['azure_vision'].get_read_result(operation_id)
                if read_result.status not in ['notStarted', 'running']:
                    break
                time.sleep(1)

            # Extract text from results
            text_parts = []
            confidence_scores = []

            if read_result.status == OperationStatusCodes.succeeded:
                for text_result in read_result.analyze_result.read_results:
                    for line in text_result.lines:
                        text_parts.append(line.text)
                        # Azure provides confidence per line
                        if hasattr(line, 'confidence'):
                            confidence_scores.append(line.confidence)
                        else:
                            confidence_scores.append(0.9)  # High default for Azure

            text = ' '.join(text_parts)
            confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.0

            close_price = self._extract_close_from_text(text)
            return close_price, confidence

        except Exception as e:
            self._log(f"Azure Computer Vision API failed ({preprocessing}): {e}")
            return None, 0.0

    def extract_ohlc_with_tesseract(self, image: Image.Image, preprocessing: str) -> Tuple[Optional[str], float]:
        """Extract Close price using Tesseract OCR."""
        try:
            # Optimized config for financial data
            config = '--psm 6 -c tessedit_char_whitelist=0123456789.,:-+ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz '
            text = pytesseract.image_to_string(image, config=config)

            # Tesseract doesn't provide confidence in this mode, use fixed value
            confidence = 0.7  # Reasonable default for Tesseract

            close_price = self._extract_close_from_text(text)
            return close_price, confidence

        except Exception as e:
            self._log(f"Tesseract OCR failed ({preprocessing}): {e}")
            return None, 0.0

    def extract_ohlc_with_easyocr(self, image: Image.Image, preprocessing: str) -> Tuple[Optional[str], float]:
        """Extract Close price using EasyOCR."""
        if not self.ocr_engines.get('easyocr'):
            return None, 0.0

        try:
            # Convert PIL image to numpy array for EasyOCR
            img_array = np.array(image)
            results = self.ocr_engines['easyocr'].readtext(img_array, detail=True)

            # Extract text and calculate average confidence
            text_parts = []
            confidences = []
            for result in results:
                text_parts.append(result[1])
                confidences.append(result[2])

            text = ' '.join(text_parts)
            confidence = sum(confidences) / len(confidences) if confidences else 0.0

            close_price = self._extract_close_from_text(text)
            return close_price, confidence

        except Exception as e:
            self._log(f"EasyOCR failed ({preprocessing}): {e}")
            return None, 0.0

    def extract_ohlc_with_paddleocr(self, image: Image.Image, preprocessing: str) -> Tuple[Optional[str], float]:
        """Extract Close price using PaddleOCR."""
        if not self.ocr_engines.get('paddleocr'):
            return None, 0.0

        try:
            # Convert PIL image to numpy array for PaddleOCR
            img_array = np.array(image)
            results = self.ocr_engines['paddleocr'].ocr(img_array, cls=True)

            # Extract text from PaddleOCR results
            text_parts = []
            confidences = []
            if results and results[0]:
                for line in results[0]:
                    if line and len(line) > 1:
                        text_parts.append(line[1][0])
                        confidences.append(line[1][1])

            text = ' '.join(text_parts)
            confidence = sum(confidences) / len(confidences) if confidences else 0.0

            close_price = self._extract_close_from_text(text)
            return close_price, confidence

        except Exception as e:
            self._log(f"PaddleOCR failed ({preprocessing}): {e}")
            return None, 0.0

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

            # Google Cloud Vision API (highest priority)
            close_price, confidence = self.extract_ohlc_with_google_vision(image, preprocessing)
            results.append(OCRResult('google_vision', preprocessing, '', close_price, confidence))

            # Microsoft Azure Computer Vision API (second highest priority)
            close_price, confidence = self.extract_ohlc_with_azure_vision(image, preprocessing)
            results.append(OCRResult('azure_vision', preprocessing, '', close_price, confidence))

            # Tesseract
            close_price, confidence = self.extract_ohlc_with_tesseract(image, preprocessing)
            results.append(OCRResult('tesseract', preprocessing, '', close_price, confidence))

            # EasyOCR
            close_price, confidence = self.extract_ohlc_with_easyocr(image, preprocessing)
            results.append(OCRResult('easyocr', preprocessing, '', close_price, confidence))

            # PaddleOCR
            close_price, confidence = self.extract_ohlc_with_paddleocr(image, preprocessing)
            results.append(OCRResult('paddleocr', preprocessing, '', close_price, confidence))

        return results

    def analyze_consensus_with_confidence(self, results: List[OCRResult]) -> Tuple[Optional[str], Dict[str, Any]]:
        """Analyze OCR results with confidence weighting and return consensus value."""
        # Filter out None results
        valid_results = [(r.close_price, r.confidence, r.engine, r.preprocessing)
                        for r in results if r.close_price is not None]

        if not valid_results:
            return None, {}

        # Weight votes by confidence with premium API bonuses
        weighted_votes = {}
        engine_votes = {}

        for price, confidence, engine, preprocessing in valid_results:
            # Boost premium cloud APIs
            if engine == 'google_vision':
                confidence *= 1.4  # 40% boost for Google Vision
            elif engine == 'azure_vision':
                confidence *= 1.3  # 30% boost for Azure Vision

            if price not in weighted_votes:
                weighted_votes[price] = 0.0
                engine_votes[price] = []

            weighted_votes[price] += confidence
            engine_votes[price].append(f"{engine}({preprocessing}): {confidence:.2f}")

        if not weighted_votes:
            return None, {}

        # Get winner by weighted score
        winner_price = max(weighted_votes, key=weighted_votes.get)
        winner_score = weighted_votes[winner_price]

        # Calculate agreement metrics
        total_premium_apis = sum(1 for _, _, engine, _ in valid_results if engine in ['google_vision', 'azure_vision'])
        premium_agreement = sum(1 for price, _, engine, _ in valid_results
                               if price == winner_price and engine in ['google_vision', 'azure_vision'])

        analysis = {
            'weighted_votes': weighted_votes,
            'engine_breakdown': engine_votes,
            'winner_score': winner_score,
            'total_votes': len(valid_results),
            'premium_apis_total': total_premium_apis,
            'premium_apis_agreement': premium_agreement,
            'premium_consensus': premium_agreement == total_premium_apis if total_premium_apis > 0 else False
        }

        return winner_price, analysis

    def scrape_close_price(self, url: str) -> Optional[str]:
        """Main method to scrape close price with ultimate multi-cloud reliability."""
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

            print("🚀 Running ULTIMATE multi-cloud OCR analysis...")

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
                print("\n=== ULTIMATE Multi-Cloud OCR Results ===")
                for result in ocr_results:
                    if result.close_price:
                        if result.engine == 'google_vision':
                            icon = "🌟"
                        elif result.engine == 'azure_vision':
                            icon = "🔷"
                        else:
                            icon = "🔍"
                        print(f"{icon} {result.engine:12} ({result.preprocessing:15}): {result.close_price} (conf: {result.confidence:.2f})")
                    else:
                        print(f"❌ {result.engine:12} ({result.preprocessing:15}): [FAILED]")

                # Analyze consensus with confidence weighting
                consensus_value, analysis = self.analyze_consensus_with_confidence(ocr_results)

                if consensus_value:
                    print(f"\n=== Ultimate Confidence-Weighted Analysis ===")
                    for price, score in analysis['weighted_votes'].items():
                        marker = "👑" if price == consensus_value else "  "
                        engines = ", ".join(analysis['engine_breakdown'][price])
                        print(f"{marker} {price}: weighted_score={score:.2f}")
                        print(f"   └─ Engines: {engines}")

                    # Premium API consensus indicator
                    if analysis['premium_consensus']:
                        print(f"🎯 PREMIUM API CONSENSUS: Both Google & Azure agree!")
                    elif analysis['premium_apis_agreement'] > 0:
                        print(f"🤝 PARTIAL PREMIUM CONSENSUS: {analysis['premium_apis_agreement']}/{analysis['premium_apis_total']} premium APIs agree")

                    print(f"\n✅ ULTIMATE CONSENSUS: {consensus_value} (score: {analysis['winner_score']:.2f})")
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
        description='Ultimate StockCharts Close price extractor using Google Vision + Azure Computer Vision + local OCR engines',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Set up cloud API credentials first:
    export GOOGLE_APPLICATION_CREDENTIALS="path/to/google-service-account-key.json"
    export AZURE_COMPUTER_VISION_KEY="your-azure-key"
    export AZURE_COMPUTER_VISION_ENDPOINT="https://your-resource.cognitiveservices.azure.com/"

    python3 stockcharts_scraper_ultimate.py --symbol NYAD
    python3 stockcharts_scraper_ultimate.py --symbol NAAD --verbose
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
    scraper = UltimateStockChartsScraper(verbose=args.verbose, timeout=args.timeout)

    try:
        url = scraper.build_url(args.symbol)
        symbol_name = args.symbol.upper()

        print("=" * 90)
        print(f"🚀 ULTIMATE Multi-Cloud StockCharts Scraper - Symbol: ${symbol_name}")
        print("=" * 90)

        # Extract close price
        close_price = scraper.scrape_close_price(url)

        if close_price:
            print(f"\n🎯 FINAL RESULT: ${symbol_name} Close Price = ${close_price}")

            # Validate against known values if available
            if symbol_name in KNOWN_VALUES:
                expected = KNOWN_VALUES[symbol_name]
                if close_price == expected:
                    print(f"✅ VALIDATION: Matches known value ({expected})")
                else:
                    print(f"⚠️  VALIDATION: Expected {expected}, got {close_price}")

            return 0
        else:
            print(f"\n❌ FAILED: Could not extract Close price for ${symbol_name}")
            return 1

    except Exception as e:
        print(f"❌ ERROR: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
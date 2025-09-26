#!/usr/bin/env python3
"""
Best-Quality StockCharts OCR Scraper
Evaluates OCR engines and uses only the most accurate ones

Usage:
    python3 stockcharts_scraper_best.py --symbol NYAD
    python3 stockcharts_scraper_best.py --symbol NAAD
"""

import argparse
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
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
    from transformers import TrOCRProcessor, VisionEncoderDecoderModel
    TROCR_AVAILABLE = True
except ImportError:
    TROCR_AVAILABLE = False

# Known correct values for validation
KNOWN_VALUES = {
    'NYAD': '-730.00',  # Correct value from visual confirmation
    'NAAD': '-685.00',  # You confirmed this is correct
}

# Constants
DEFAULT_TIMEOUT = 30
USER_AGENT = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
BASE_URL = "https://stockcharts.com/h-sc/ui"
DEFAULT_PARAMS = {
    'p': 'D', 'b': '7', 'g': '0',
    'id': 'p85932090941', 'a': '269536931', 'r': '1356988897555'
}


class OCREngine:
    """Represents an OCR engine with quality scoring by preprocessing method."""
    def __init__(self, name: str, engine_obj: Any = None):
        self.name = name
        self.engine_obj = engine_obj
        self.preprocessing_scores = {}  # Track accuracy by preprocessing method
        self.overall_accuracy_score = 0.0

    def update_score(self, predicted: str, actual: str, preprocessing: str):
        """Update accuracy score based on prediction and preprocessing method."""
        if preprocessing not in self.preprocessing_scores:
            self.preprocessing_scores[preprocessing] = {
                'total': 0, 'successful': 0, 'correct': 0, 'score': 0.0
            }

        stats = self.preprocessing_scores[preprocessing]
        stats['total'] += 1

        if predicted:
            stats['successful'] += 1
            if predicted == actual:
                stats['correct'] += 1

        # Calculate score for this preprocessing method
        if stats['total'] > 0:
            extraction_rate = stats['successful'] / stats['total']
            accuracy_rate = stats['correct'] / stats['total']
            stats['score'] = (extraction_rate * 0.2) + (accuracy_rate * 0.8)  # Weight accuracy very highly

        # Update overall score (average of best preprocessing methods)
        scores = [s['score'] for s in self.preprocessing_scores.values() if s['score'] > 0]
        self.overall_accuracy_score = max(scores) if scores else 0.0

    def get_best_preprocessing_methods(self, min_score: float = 0.7) -> List[str]:
        """Get preprocessing methods that meet minimum quality threshold."""
        return [method for method, stats in self.preprocessing_scores.items()
                if stats['score'] >= min_score]

    def __str__(self):
        total_correct = sum(s['correct'] for s in self.preprocessing_scores.values())
        total_attempts = sum(s['total'] for s in self.preprocessing_scores.values())
        best_methods = self.get_best_preprocessing_methods()
        return f"{self.name}: Overall={self.overall_accuracy_score:.3f} ({total_correct}/{total_attempts} correct) Best methods: {best_methods}"


class OCRResult:
    """Represents a single OCR result."""
    def __init__(self, engine: str, preprocessing: str, raw_text: str, close_price: Optional[str]):
        self.engine = engine
        self.preprocessing = preprocessing
        self.raw_text = raw_text
        self.close_price = close_price


class BestQualityStockChartsScraper:
    """Stock scraper using only the best-performing OCR engines."""

    def __init__(self, verbose: bool = False, timeout: int = DEFAULT_TIMEOUT):
        self.verbose = verbose
        self.timeout = timeout
        self.session = self._setup_session()
        self.ocr_engines = self._initialize_ocr_engines()
        self.quality_threshold = 0.5  # Only use engines with score >= 0.5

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

    def _initialize_ocr_engines(self) -> Dict[str, OCREngine]:
        """Initialize and evaluate OCR engines."""
        engines = {}

        # Tesseract (always available)
        engines['tesseract'] = OCREngine('tesseract', True)

        # EasyOCR
        if EASYOCR_AVAILABLE:
            try:
                easyocr_reader = easyocr.Reader(['en'], gpu=False, verbose=False)
                engines['easyocr'] = OCREngine('easyocr', easyocr_reader)
                self._log("EasyOCR initialized successfully")
            except Exception as e:
                self._log(f"EasyOCR initialization failed: {e}")

        # TrOCR (Microsoft's transformer-based OCR)
        if TROCR_AVAILABLE:
            try:
                processor = TrOCRProcessor.from_pretrained("microsoft/trocr-base-printed")
                model = VisionEncoderDecoderModel.from_pretrained("microsoft/trocr-base-printed")
                engines['trocr'] = OCREngine('trocr', {'processor': processor, 'model': model})
                self._log("TrOCR initialized successfully")
            except Exception as e:
                self._log(f"TrOCR initialization failed: {e}")

        available = list(engines.keys())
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
        """Create optimized image variations for OCR."""
        variations = {}

        # 1. Original image
        variations['original'] = image.copy()

        # 2. High contrast version - best for text recognition
        contrast_img = image.copy()
        if contrast_img.mode != 'L':
            contrast_img = contrast_img.convert('L')
        enhancer = ImageEnhance.Contrast(contrast_img)
        variations['high_contrast'] = enhancer.enhance(3.0)

        # 3. Scaled up version (3x for better small text recognition)
        width, height = image.size
        variations['scaled_3x'] = image.resize((width * 3, height * 3), Image.LANCZOS)

        # 4. Enhanced + scaled combination (most effective)
        enhanced = contrast_img.copy()
        enhancer = ImageEnhance.Sharpness(enhanced)
        enhanced = enhancer.enhance(2.0)
        variations['enhanced_scaled'] = enhanced.resize((width * 2, height * 2), Image.LANCZOS)

        self._log(f"Created {len(variations)} optimized image variations")
        return variations

    def extract_with_tesseract(self, image: Image.Image, preprocessing: str) -> Optional[str]:
        """Extract Close price using Tesseract OCR."""
        try:
            # Multiple configurations for different image types
            configs = [
                '--psm 6 -c tessedit_char_whitelist=0123456789.,:-+ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz ',
                '--psm 7 -c tessedit_char_whitelist=0123456789.,:-+ ',
                '--psm 8 -c tessedit_char_whitelist=0123456789.,:-+ ',
                '--psm 13',  # Raw line
            ]

            for config in configs:
                try:
                    text = pytesseract.image_to_string(image, config=config)
                    result = self._extract_close_from_text(text)
                    if result:
                        return result
                except:
                    continue
            return None
        except Exception as e:
            self._log(f"Tesseract OCR failed ({preprocessing}): {e}")
            return None

    def extract_with_easyocr(self, image: Image.Image, preprocessing: str) -> Optional[str]:
        """Extract Close price using EasyOCR."""
        engine = self.ocr_engines.get('easyocr')
        if not engine or not engine.engine_obj:
            return None

        try:
            img_array = np.array(image)
            results = engine.engine_obj.readtext(img_array, detail=0)
            text = ' '.join(results)
            return self._extract_close_from_text(text)
        except Exception as e:
            self._log(f"EasyOCR failed ({preprocessing}): {e}")
            return None

    def extract_with_trocr(self, image: Image.Image, preprocessing: str) -> Optional[str]:
        """Extract Close price using TrOCR."""
        engine = self.ocr_engines.get('trocr')
        if not engine or not engine.engine_obj:
            return None

        try:
            processor = engine.engine_obj['processor']
            model = engine.engine_obj['model']

            # Convert to RGB for TrOCR
            if image.mode != 'RGB':
                image = image.convert('RGB')

            pixel_values = processor(images=image, return_tensors="pt").pixel_values
            generated_ids = model.generate(pixel_values)
            generated_text = processor.batch_decode(generated_ids, skip_special_tokens=True)[0]

            return self._extract_close_from_text(generated_text)
        except Exception as e:
            self._log(f"TrOCR failed ({preprocessing}): {e}")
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

    def evaluate_engines_on_symbol(self, symbol: str) -> None:
        """Evaluate all OCR engines on a specific symbol."""
        known_value = KNOWN_VALUES.get(symbol)
        if not known_value:
            self._log(f"No known value for {symbol}, skipping evaluation")
            return

        print(f"\n🧪 Evaluating OCR engines on ${symbol} (expected: {known_value})")

        url = self.build_url(symbol)
        response = self.session.get(url, timeout=self.timeout)
        chart_url = self.find_chart_image_url(response.content.decode('utf-8'), url)

        if not chart_url:
            return

        img_response = self.session.get(chart_url, timeout=self.timeout)
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as temp_file:
            temp_file.write(img_response.content)
            temp_filename = temp_file.name

        try:
            image = Image.open(temp_filename)
            image_variations = self.create_image_variations(image)

            # Test each engine on each variation
            for preprocessing, img in image_variations.items():
                results = {
                    'tesseract': self.extract_with_tesseract(img, preprocessing),
                    'easyocr': self.extract_with_easyocr(img, preprocessing),
                    'trocr': self.extract_with_trocr(img, preprocessing),
                }

                for engine_name, result in results.items():
                    if engine_name in self.ocr_engines:
                        self.ocr_engines[engine_name].update_score(result, known_value, preprocessing)
                        if result:
                            status = "✅" if result == known_value else "❌"
                            print(f"  {engine_name:10} ({preprocessing:15}): {result} {status}")

        finally:
            if os.path.exists(temp_filename):
                os.remove(temp_filename)

    def get_best_engines(self) -> Dict[str, List[str]]:
        """Get list of best-performing OCR engines and their best preprocessing methods."""
        best_engines = {}
        print(f"\n📊 OCR Engine Quality Assessment:")
        for engine_name, engine in self.ocr_engines.items():
            print(f"  {engine}")
            if engine.overall_accuracy_score >= self.quality_threshold:
                best_methods = engine.get_best_preprocessing_methods(min_score=0.7)
                if best_methods:  # Only include if there are high-quality methods
                    best_engines[engine_name] = best_methods

        if best_engines:
            print(f"\n🏆 Best engines and methods (score >= {self.quality_threshold}):")
            for engine, methods in best_engines.items():
                print(f"  {engine}: {', '.join(methods)}")
        else:
            print(f"\n⚠️  No engines meet quality threshold >= {self.quality_threshold}")

        return best_engines

    def scrape_with_best_engines(self, symbol: str) -> Optional[str]:
        """Scrape using only the best-performing engines."""
        url = self.build_url(symbol)
        response = self.session.get(url, timeout=self.timeout)
        chart_url = self.find_chart_image_url(response.content.decode('utf-8'), url)

        if not chart_url:
            return None

        img_response = self.session.get(chart_url, timeout=self.timeout)
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as temp_file:
            temp_file.write(img_response.content)
            temp_filename = temp_file.name

        try:
            image = Image.open(temp_filename)
            image_variations = self.create_image_variations(image)

            best_engines = self.get_best_engines()
            if not best_engines:
                print("⚠️  No engines meet quality threshold, using all available with all methods")
                best_engines = {engine_name: list(image_variations.keys())
                               for engine_name in self.ocr_engines.keys()}

            results = []
            print(f"\n🔍 Extracting with best engine+method combinations")
            print("\n=== OCR Results (High-Quality Only) ===")

            for engine_name, best_methods in best_engines.items():
                for preprocessing in best_methods:
                    if preprocessing not in image_variations:
                        continue

                    img = image_variations[preprocessing]

                    if engine_name == 'tesseract':
                        result = self.extract_with_tesseract(img, preprocessing)
                    elif engine_name == 'easyocr':
                        result = self.extract_with_easyocr(img, preprocessing)
                    elif engine_name == 'trocr':
                        result = self.extract_with_trocr(img, preprocessing)
                    else:
                        continue

                    if result:
                        results.append(result)
                        engine = self.ocr_engines[engine_name]
                        method_score = engine.preprocessing_scores.get(preprocessing, {}).get('score', 0.0)
                        print(f"{engine_name:10} ({preprocessing:15}): {result} (method score: {method_score:.3f})")

            # Consensus from best engines only
            if results:
                counter = Counter(results)
                consensus = counter.most_common(1)[0][0]
                total_votes = len(results)
                winning_votes = counter[consensus]

                print(f"\n=== Consensus Analysis (Best Engines Only) ===")
                for value, count in counter.items():
                    percentage = (count / total_votes) * 100
                    marker = "👑" if value == consensus else "  "
                    print(f"{marker} {value}: {count}/{total_votes} votes ({percentage:.1f}%)")

                return consensus

            return None

        finally:
            if os.path.exists(temp_filename):
                os.remove(temp_filename)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description='Best-quality StockCharts Close price extractor',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python3 stockcharts_scraper_best.py --symbol NYAD
    python3 stockcharts_scraper_best.py --symbol NAAD --verbose
        """
    )

    parser.add_argument('--symbol', '-s', required=True,
                       help='Stock symbol (e.g., NYAD, NAAD)')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Show detailed debug output')
    parser.add_argument('--timeout', '-t', type=int, default=DEFAULT_TIMEOUT,
                       help=f'Request timeout in seconds (default: {DEFAULT_TIMEOUT})')
    parser.add_argument('--evaluate', action='store_true',
                       help='Run quality evaluation on known symbols first')

    args = parser.parse_args()

    # Initialize scraper
    scraper = BestQualityStockChartsScraper(verbose=args.verbose, timeout=args.timeout)

    try:
        symbol_name = args.symbol.upper()

        print("=" * 70)
        print(f"Best-Quality StockCharts Scraper - Symbol: ${symbol_name}")
        print("=" * 70)

        # Run evaluation on known symbols if requested
        if args.evaluate:
            print("🧪 Running OCR engine quality evaluation...")
            for eval_symbol in KNOWN_VALUES.keys():
                scraper.evaluate_engines_on_symbol(eval_symbol)

        # Extract close price using best engines
        print(f"\n🎯 Extracting Close price for ${symbol_name}")
        close_price = scraper.scrape_with_best_engines(symbol_name)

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
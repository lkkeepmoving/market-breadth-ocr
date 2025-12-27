#!/usr/bin/env python3
"""
Compare OCR results from Azure and Google Cloud Vision side by side.

Usage:
    python3 compare_ocr_services.py --image "/path/to/chart.png"
    python3 compare_ocr_services.py --image "chart.png" --output comparison.txt
    python3 compare_ocr_services.py --image "chart.png" --normalize  # Unified format
"""

import argparse
import sys
import re
from pathlib import Path

# Import our extraction modules
try:
    from extract_all_text import AzureOCRExtractor
    AZURE_AVAILABLE = True
except ImportError:
    AZURE_AVAILABLE = False
    print("Warning: Azure OCR not available")

try:
    from extract_all_text_google import GoogleVisionOCRExtractor
    GOOGLE_AVAILABLE = True
except ImportError:
    GOOGLE_AVAILABLE = False
    print("Warning: Google Vision OCR not available")


def normalize_ocr_text(text: str) -> str:
    """
    Normalize OCR text to a consistent format for better comparison.

    Removes extra spaces around punctuation, standardizes formats.

    Args:
        text: Raw OCR text

    Returns:
        Normalized text
    """
    if not text:
        return text

    # Remove leading/trailing whitespace
    text = text.strip()

    # Remove spaces around hyphens in dates (e.g., "19 - Dec - 2025" -> "19-Dec-2025")
    text = re.sub(r'(\d+)\s*-\s*([A-Za-z]{3})\s*-\s*(\d{4})', r'\1-\2-\3', text)

    # Remove spaces inside parentheses (e.g., "( Daily )" -> "(Daily)")
    text = re.sub(r'\(\s+', '(', text)
    text = re.sub(r'\s+\)', ')', text)

    # Remove spaces around parentheses with numbers (e.g., "EMA ( 19 )" -> "EMA(19)")
    text = re.sub(r'([A-Z]+)\s+\(\s*(\d+)\s*\)', r'\1(\2)', text)

    # Remove leading dash (with or without space) (e.g., "- $NAAD" or "-EMA" -> "$NAAD" or "EMA")
    text = re.sub(r'^-\s*', '', text)

    # Remove leading symbols like @ (e.g., "@StockCharts.com" -> "StockCharts.com")
    text = re.sub(r'^[@⚫]\s*', '', text)

    # Normalize spaces around operators in percentages (e.g., "( -13.44 % )" -> "(-13.44%)")
    text = re.sub(r'\(\s*(-?\d+\.?\d*)\s*%\s*\)', r'(\1%)', text)

    # Remove trailing symbols like ▼
    text = re.sub(r'\s*[▼▲]+\s*$', '', text)

    # Normalize multiple spaces to single space
    text = re.sub(r'\s+', ' ', text)

    # Remove space before "Chg" dash (e.g., "Chg - 145" -> "Chg -145")
    text = re.sub(r'Chg\s+-\s+', 'Chg -', text)

    # Remove trailing period after numbers (e.g., "1006.00." -> "1006.00")
    text = re.sub(r'(\d+\.\d+)\.$', r'\1', text)
    text = re.sub(r'(\d+)\.$', r'\1', text)

    # Add space between EMA(n) and negative numbers (e.g., "EMA(39)-98.86" -> "EMA(39) -98.86")
    text = re.sub(r'(EMA\(\d+\))(-\d+\.?\d*)', r'\1 \2', text)

    return text.strip()


def normalize_text_lines(lines: list) -> list:
    """
    Normalize a list of text lines.

    Args:
        lines: List of text lines

    Returns:
        List of normalized text lines (empty lines removed)
    """
    normalized = []
    for line in lines:
        norm_line = normalize_ocr_text(line)
        if norm_line:  # Skip empty lines
            normalized.append(norm_line)
    return normalized


def extract_key_indicators(ocr_result, normalize=True):
    """
    Extract key trading indicators from OCR text.

    Returns dict with structure:
    {
        'date': {
            'original': '19 - Dec - 2025',
            'normalized': '19-Dec-2025',
            'found': True
        },
        'symbol_daily': {...},
        ...
    }

    Args:
        ocr_result: OCR extraction result dict
        normalize: If True, normalize the extracted values

    Returns:
        Dictionary of extracted indicators with original and normalized values
    """
    # Combine all text for searching
    all_text = '\n'.join(ocr_result.get('all_text_lines', []))

    indicators = {}

    # Date (e.g., "19-Dec-2025")
    date_match = re.search(r'(\d{1,2}\s*-\s*[A-Za-z]{3}\s*-\s*\d{4})', all_text)
    if date_match:
        original = date_match.group(1)
        indicators['date'] = {
            'original': original,
            'normalized': normalize_ocr_text(original) if normalize else original,
            'found': True
        }
    else:
        indicators['date'] = {'original': None, 'normalized': None, 'found': False}

    # Symbol daily value (e.g., "$NAAD (Daily) 934.00")
    symbol_match = re.search(r'(-?\s*\$\s*[A-Z]+\s*\(\s*Daily\s*\)\s*[-\d.]+)', all_text, re.IGNORECASE)
    if symbol_match:
        original = symbol_match.group(1)
        indicators['symbol_daily'] = {
            'original': original,
            'normalized': normalize_ocr_text(original) if normalize else original,
            'found': True
        }
    else:
        indicators['symbol_daily'] = {'original': None, 'normalized': None, 'found': False}

    # EMA(19)
    ema19_match = re.search(r'(-?\s*[⚫@]?\s*EMA\s*\(\s*19\s*\)\s*[-\d.]+)', all_text, re.IGNORECASE)
    if ema19_match:
        original = ema19_match.group(1)
        indicators['ema_19'] = {
            'original': original,
            'normalized': normalize_ocr_text(original) if normalize else original,
            'found': True
        }
    else:
        indicators['ema_19'] = {'original': None, 'normalized': None, 'found': False}

    # EMA(39)
    ema39_match = re.search(r'(-?\s*[⚫@]?\s*EMA\s*\(\s*39\s*\)\s*[-\d.]+)', all_text, re.IGNORECASE)
    if ema39_match:
        original = ema39_match.group(1)
        indicators['ema_39'] = {
            'original': original,
            'normalized': normalize_ocr_text(original) if normalize else original,
            'found': True
        }
    else:
        indicators['ema_39'] = {'original': None, 'normalized': None, 'found': False}

    # Close price
    close_match = re.search(r'(Close\s+[-\d.]+)', all_text, re.IGNORECASE)
    if close_match:
        original = close_match.group(1)
        indicators['close'] = {
            'original': original,
            'normalized': normalize_ocr_text(original) if normalize else original,
            'found': True
        }
    else:
        indicators['close'] = {'original': None, 'normalized': None, 'found': False}

    return indicators


def compare_indicators(azure_indicators, google_indicators):
    """
    Compare indicators between Azure and Google.

    Args:
        azure_indicators: Indicators extracted from Azure OCR
        google_indicators: Indicators extracted from Google OCR

    Returns:
        Dictionary with comparison results for each indicator
    """
    comparison = {}

    all_keys = set(azure_indicators.keys()) | set(google_indicators.keys())

    for key in all_keys:
        azure_data = azure_indicators.get(key, {})
        google_data = google_indicators.get(key, {})

        # Compare normalized values (strict match)
        azure_norm = azure_data.get('normalized')
        google_norm = google_data.get('normalized')

        match = (azure_norm == google_norm) and (azure_norm is not None)

        comparison[key] = {
            'azure_original': azure_data.get('original'),
            'google_original': google_data.get('original'),
            'azure_normalized': azure_norm,
            'google_normalized': google_norm,
            'match': match,
            'azure_found': azure_data.get('found', False),
            'google_found': google_data.get('found', False)
        }

    return comparison


def print_indicators_comparison(comparison, image_path):
    """
    Print formatted comparison of key indicators with 6 columns.

    Column order: Indicator, Azure (Original), Azure (Normalized),
                  Google (Normalized), Google (Original), Match

    Args:
        comparison: Comparison results dict
        image_path: Path to the image being compared
    """
    print("\n" + "="*150)
    print("KEY INDICATORS COMPARISON")
    print("="*150)

    print(f"\nImage: {image_path}\n")

    # Header - Note: Google Normalized comes before Google Original
    print(f"{'Indicator':<15} {'Azure (Original)':<28} {'Azure (Normalized)':<28} {'Google (Normalized)':<28} {'Google (Original)':<28} {'Match':<5}")
    print("-" * 150)

    # Friendly names
    names = {
        'date': 'Date',
        'symbol_daily': 'Symbol Daily',
        'ema_19': 'EMA(19)',
        'ema_39': 'EMA(39)',
        'close': 'Close'
    }

    matches = 0
    total = 0

    for key in ['date', 'symbol_daily', 'ema_19', 'ema_39', 'close']:
        if key not in comparison:
            continue

        data = comparison[key]
        name = names.get(key, key)

        # Get values
        azure_orig = data['azure_original'] or 'NOT FOUND'
        azure_norm = data['azure_normalized'] or 'NOT FOUND'
        google_orig = data['google_original'] or 'NOT FOUND'
        google_norm = data['google_normalized'] or 'NOT FOUND'

        # Truncate long values
        azure_orig_display = azure_orig[:26] + '..' if len(str(azure_orig)) > 28 else str(azure_orig)
        azure_norm_display = azure_norm[:26] + '..' if len(str(azure_norm)) > 28 else str(azure_norm)
        google_orig_display = google_orig[:26] + '..' if len(str(google_orig)) > 28 else str(google_orig)
        google_norm_display = google_norm[:26] + '..' if len(str(google_norm)) > 28 else str(google_norm)

        match_symbol = '✓' if data['match'] else '✗'

        # Print with Google Normalized before Google Original
        print(f"{name:<15} {azure_orig_display:<28} {azure_norm_display:<28} {google_norm_display:<28} {google_orig_display:<28} {match_symbol:<5}")

        # Count matches
        if data['azure_found'] and data['google_found']:
            total += 1
            if data['match']:
                matches += 1

    # Summary
    print("\n" + "-" * 150)
    if total > 0:
        print(f"Match Rate: {matches}/{total} ({matches/total*100:.1f}%)")
    else:
        print("No common indicators found")


def compare_results(image_path: str, verbose: bool = False):
    """Compare OCR results from both services."""

    results = {
        "image_path": image_path,
        "azure": None,
        "google": None
    }

    # Azure extraction
    if AZURE_AVAILABLE:
        try:
            print("\n" + "="*80)
            print("AZURE DOCUMENT INTELLIGENCE")
            print("="*80)

            # Load credentials from environment
            import os
            from dotenv import load_dotenv
            load_dotenv()

            endpoint = os.getenv("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT")
            api_key = os.getenv("AZURE_DOCUMENT_INTELLIGENCE_KEY")

            if not endpoint or not api_key:
                raise ValueError("Azure credentials not found in environment variables")

            azure_extractor = AzureOCRExtractor(endpoint=endpoint, api_key=api_key)
            results["azure"] = azure_extractor.extract_text_from_image(image_path, verbose=verbose)
            print(f"✓ Azure: Extracted {len(results['azure']['all_text_lines'])} lines")
        except Exception as e:
            print(f"✗ Azure Error: {e}")
            results["azure"] = {"error": str(e)}
    else:
        print("\n✗ Azure OCR not available (missing dependencies or credentials)")

    # Google extraction
    if GOOGLE_AVAILABLE:
        try:
            print("\n" + "="*80)
            print("GOOGLE CLOUD VISION")
            print("="*80)
            google_extractor = GoogleVisionOCRExtractor()
            results["google"] = google_extractor.extract_text_from_image(image_path, verbose=verbose)
            print(f"✓ Google: Extracted {len(results['google']['all_text_lines'])} lines")
        except Exception as e:
            print(f"✗ Google Error: {e}")
            results["google"] = {"error": str(e)}
    else:
        print("\n✗ Google Vision OCR not available (missing dependencies or credentials)")

    return results


def print_comparison(results: dict, normalize: bool = False):
    """Print side-by-side comparison.

    Args:
        results: Comparison results dict
        normalize: If True, normalize text before comparison
    """

    print("\n" + "="*80)
    print("COMPARISON SUMMARY" + (" (Normalized)" if normalize else ""))
    print("="*80)

    azure_data = results.get("azure")
    google_data = results.get("google")

    # Get lines
    azure_lines_raw = azure_data.get("all_text_lines", []) if azure_data and "error" not in azure_data else []
    google_lines_raw = google_data.get("all_text_lines", []) if google_data and "error" not in google_data else []

    # Normalize if requested
    if normalize:
        azure_lines_list = normalize_text_lines(azure_lines_raw)
        google_lines_list = normalize_text_lines(google_lines_raw)
    else:
        azure_lines_list = azure_lines_raw
        google_lines_list = google_lines_raw

    # Count lines
    azure_lines = len(azure_lines_list)
    google_lines = len(google_lines_list)

    print(f"\nImage: {results['image_path']}")
    print(f"\nAzure Document Intelligence:")
    print(f"  Lines extracted: {azure_lines}")
    if azure_data and "error" in azure_data:
        print(f"  Error: {azure_data['error']}")

    print(f"\nGoogle Cloud Vision:")
    print(f"  Lines extracted: {google_lines}")
    if google_data and "error" in google_data:
        print(f"  Error: {google_data['error']}")

    # Side by side text comparison
    if azure_data and google_data and "error" not in azure_data and "error" not in google_data:
        print("\n" + "="*80)
        print("TEXT COMPARISON (First 30 lines)")
        print("="*80)

        max_lines = max(len(azure_lines_list), len(google_lines_list))
        display_lines = min(max_lines, 30)

        print(f"\n{'#':<4} {'AZURE':<37} | {'GOOGLE':<37}")
        print("-" * 80)

        matches = 0
        for i in range(display_lines):
            azure_text = azure_lines_list[i] if i < len(azure_lines_list) else ""
            google_text = google_lines_list[i] if i < len(google_lines_list) else ""

            # Truncate long lines for display
            azure_display = azure_text[:35] + ".." if len(azure_text) > 37 else azure_text
            google_display = google_text[:35] + ".." if len(google_text) > 37 else google_text

            # Compare original (or normalized) text
            match_indicator = "✓" if azure_text.strip() == google_text.strip() else "✗"
            if azure_text.strip() == google_text.strip():
                matches += 1

            print(f"{i+1:<4} {azure_display:<37} | {google_display:<37} {match_indicator}")

        if max_lines > 30:
            print(f"\n... and {max_lines - 30} more lines")

        # Print match statistics
        print(f"\nMatching lines: {matches}/{display_lines} ({matches/display_lines*100:.1f}%)")


def save_comparison(results: dict, output_path: str):
    """Save comparison to file."""

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("="*80 + "\n")
        f.write("OCR SERVICES COMPARISON\n")
        f.write("="*80 + "\n\n")
        f.write(f"Image: {results['image_path']}\n\n")

        # Azure results
        f.write("-"*80 + "\n")
        f.write("AZURE DOCUMENT INTELLIGENCE\n")
        f.write("-"*80 + "\n")
        azure_data = results.get("azure")
        if azure_data and "error" not in azure_data:
            f.write(azure_data.get("all_text_combined", ""))
            f.write(f"\n\nTotal lines: {len(azure_data.get('all_text_lines', []))}\n")
        elif azure_data:
            f.write(f"Error: {azure_data['error']}\n")
        else:
            f.write("Not available\n")

        # Google results
        f.write("\n" + "-"*80 + "\n")
        f.write("GOOGLE CLOUD VISION\n")
        f.write("-"*80 + "\n")
        google_data = results.get("google")
        if google_data and "error" not in google_data:
            f.write(google_data.get("full_text", ""))
            f.write(f"\n\nTotal lines: {len(google_data.get('all_text_lines', []))}\n")
        elif google_data:
            f.write(f"Error: {google_data['error']}\n")
        else:
            f.write("Not available\n")

    print(f"\nComparison saved to: {output_path}")


def main():
    """Main function."""
    parser = argparse.ArgumentParser(
        description="Compare OCR results from Azure and Google Cloud Vision"
    )

    parser.add_argument(
        "--image",
        required=True,
        help="Path to image file"
    )
    parser.add_argument(
        "--output",
        help="Output file path (optional)"
    )
    parser.add_argument(
        "--normalize",
        action="store_true",
        help="Normalize text format before comparison (removes extra spaces, standardizes punctuation)"
    )
    parser.add_argument(
        "--indicators-only",
        action="store_true",
        help="Extract and compare only key trading indicators (Date, Symbol Daily, EMA values, Close)"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Verbose output"
    )

    args = parser.parse_args()

    if not Path(args.image).exists():
        print(f"Error: Image not found: {args.image}")
        sys.exit(1)

    # Run comparison
    results = compare_results(args.image, verbose=args.verbose)

    # Check if indicators-only mode
    if args.indicators_only:
        # Extract key indicators from both services
        azure_indicators = {}
        google_indicators = {}

        if results.get("azure") and "error" not in results["azure"]:
            azure_indicators = extract_key_indicators(results["azure"], normalize=args.normalize)

        if results.get("google") and "error" not in results["google"]:
            google_indicators = extract_key_indicators(results["google"], normalize=args.normalize)

        # Compare indicators
        if azure_indicators or google_indicators:
            comparison = compare_indicators(azure_indicators, google_indicators)
            print_indicators_comparison(comparison, args.image)
        else:
            print("\nNo indicators extracted from either service")
    else:
        # Print full text comparison
        print_comparison(results, normalize=args.normalize)

    # Save if requested
    if args.output:
        save_comparison(results, args.output)


if __name__ == "__main__":
    main()

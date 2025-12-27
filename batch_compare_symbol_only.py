#!/usr/bin/env python3
"""
Batch comparison of OCR results for NAAD/NYAD only chart images.

Processes all "only" charts across multiple directories and generates an aggregate
comparison report showing Azure vs Google Cloud Vision accuracy for:
- Date
- Symbol Daily
- Last (before 1 PM) or Close (at or after 1 PM)

Usage:
    python3 batch_compare_symbol_only.py --results-dir results/
    python3 batch_compare_symbol_only.py --results-dir results/ --output batch_report.txt
    python3 batch_compare_symbol_only.py --results-dir results/ -v
"""

import argparse
import sys
import os
import re
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
import time

# Import our comparison modules
try:
    from compare_ocr_services import (
        normalize_ocr_text,
        compare_results,
        AZURE_AVAILABLE,
        GOOGLE_AVAILABLE
    )
except ImportError as e:
    print(f"Error importing comparison modules: {e}")
    sys.exit(1)


def parse_timestamp_from_folder(folder_name: str) -> tuple:
    """
    Parse timestamp from folder name and determine if before/after 1 PM.

    Args:
        folder_name: Folder name like "20251219_130801"

    Returns:
        Tuple of (datetime object, is_before_1pm)
    """
    # Expected format: YYYYMMDD_HHMMSS
    match = re.match(r'(\d{8})_(\d{6})', folder_name)
    if not match:
        return None, None

    date_part = match.group(1)
    time_part = match.group(2)

    # Parse datetime
    try:
        dt = datetime.strptime(f"{date_part}{time_part}", "%Y%m%d%H%M%S")

        # Check if before 1 PM (13:00:00)
        # Before 1 PM: hour < 13 OR (hour == 12 and any time before 13:00:00)
        is_before_1pm = dt.hour < 13

        return dt, is_before_1pm
    except ValueError:
        return None, None


def extract_symbol_only_indicators(ocr_result, use_last: bool, normalize=True):
    """
    Extract key trading indicators from NAAD/NYAD only chart OCR text.

    Args:
        ocr_result: OCR extraction result dict
        use_last: If True, look for "Last", otherwise look for "Close"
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
    symbol_match = re.search(r'(-?\s*\$\s*[A-Z]+\s*\(\s*Daily\s*\)\s*[-\d.]+\.?)', all_text, re.IGNORECASE)
    if symbol_match:
        original = symbol_match.group(1)
        indicators['symbol_daily'] = {
            'original': original,
            'normalized': normalize_ocr_text(original) if normalize else original,
            'found': True
        }
    else:
        indicators['symbol_daily'] = {'original': None, 'normalized': None, 'found': False}

    # Last or Close price (based on timestamp)
    # We call this field "last" regardless of whether it's Last or Close
    if use_last:
        # Look for "Last" before 1 PM
        last_match = re.search(r'(Last\s+[-\d.]+\.?)', all_text, re.IGNORECASE)
        if last_match:
            original = last_match.group(1)
            indicators['last'] = {
                'original': original,
                'normalized': normalize_ocr_text(original) if normalize else original,
                'found': True,
                'type': 'Last'
            }
        else:
            indicators['last'] = {'original': None, 'normalized': None, 'found': False, 'type': 'Last'}
    else:
        # Look for "Close" at or after 1 PM
        close_match = re.search(r'(Close\s+[-\d.]+\.?)', all_text, re.IGNORECASE)
        if close_match:
            original = close_match.group(1)
            indicators['last'] = {
                'original': original,
                'normalized': normalize_ocr_text(original) if normalize else original,
                'found': True,
                'type': 'Close'
            }
        else:
            indicators['last'] = {'original': None, 'normalized': None, 'found': False, 'type': 'Close'}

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
            'google_found': google_data.get('found', False),
            'type': azure_data.get('type') or google_data.get('type')
        }

    return comparison


def find_symbol_only_charts(results_dir: str, patterns: List[str]) -> List[tuple]:
    """
    Find all "only" chart images in the results directory.

    Args:
        results_dir: Root results directory
        patterns: List of filename patterns to match

    Returns:
        List of tuples: (Path object, is_before_1pm, datetime)
    """
    results_path = Path(results_dir)
    if not results_path.exists():
        raise FileNotFoundError(f"Results directory not found: {results_dir}")

    found_files = []

    # Iterate through subdirectories
    for subdir in sorted(results_path.iterdir()):
        if not subdir.is_dir():
            continue

        # Parse timestamp from folder name
        dt, is_before_1pm = parse_timestamp_from_folder(subdir.name)
        if dt is None:
            continue

        # Look for matching files in this subdirectory
        for pattern in patterns:
            matches = list(subdir.glob(pattern))
            for match in matches:
                found_files.append((match, is_before_1pm, dt))

    return found_files


def process_single_image(image_path: Path, is_before_1pm: bool, timestamp: datetime, verbose: bool = False) -> Dict[str, Any]:
    """
    Process a single image and extract comparison results.

    Args:
        image_path: Path to the image file
        is_before_1pm: Whether the chart is before 1 PM (use Last vs Close)
        timestamp: Datetime of the chart
        verbose: Print verbose OCR output

    Returns:
        Dictionary with comparison results
    """
    result = {
        'file_path': str(image_path),
        'file_name': image_path.name,
        'directory': image_path.parent.name,
        'timestamp': timestamp,
        'is_before_1pm': is_before_1pm,
        'success': False,
        'error': None,
        'comparison': None,
        'match_count': 0,
        'total_indicators': 0,
        'match_rate': 0.0,
        'mismatched_indicators': []
    }

    try:
        # Run OCR on both services
        ocr_results = compare_results(str(image_path), verbose=verbose)

        # Extract indicators (always use normalization)
        azure_indicators = {}
        google_indicators = {}

        if ocr_results.get("azure") and "error" not in ocr_results["azure"]:
            azure_indicators = extract_symbol_only_indicators(
                ocr_results["azure"],
                use_last=is_before_1pm,
                normalize=True
            )

        if ocr_results.get("google") and "error" not in ocr_results["google"]:
            google_indicators = extract_symbol_only_indicators(
                ocr_results["google"],
                use_last=is_before_1pm,
                normalize=True
            )

        # Compare indicators
        if not azure_indicators and not google_indicators:
            result['error'] = "No indicators extracted from either service"
            return result

        comparison = compare_indicators(azure_indicators, google_indicators)
        result['comparison'] = comparison
        result['success'] = True

        # Calculate match statistics
        matches = 0
        total = 0
        mismatched = []

        for key in ['date', 'symbol_daily', 'last']:
            if key in comparison:
                data = comparison[key]
                if data['azure_found'] and data['google_found']:
                    total += 1
                    if data['match']:
                        matches += 1
                    else:
                        mismatched.append(key)

        result['match_count'] = matches
        result['total_indicators'] = total
        result['match_rate'] = (matches / total * 100.0) if total > 0 else 0.0
        result['mismatched_indicators'] = mismatched

    except Exception as e:
        result['error'] = str(e)

    return result


def generate_report(results: List[Dict[str, Any]], output_file: str = None):
    """
    Generate and print/save the comparison report.

    Args:
        results: List of comparison results
        output_file: Optional output file path
    """
    # Prepare output
    lines = []

    def add_line(text=""):
        lines.append(text)
        print(text)

    # Header
    add_line("=" * 100)
    add_line("BATCH OCR COMPARISON REPORT - Symbol Only Charts (Last/Close)")
    add_line("=" * 100)
    add_line(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    add_line()

    # Count successes and failures
    successful = [r for r in results if r['success']]
    failed = [r for r in results if not r['success']]

    add_line(f"Total Images Processed: {len(results)}")

    # Count by chart type
    naad_charts = [r for r in results if 'NAAD' in r['file_name']]
    nyad_charts = [r for r in results if 'NYAD' in r['file_name']]
    before_1pm = [r for r in successful if r['is_before_1pm']]
    after_1pm = [r for r in successful if not r['is_before_1pm']]

    add_line(f"  - NAAD only charts: {len(naad_charts)}")
    add_line(f"  - NYAD only charts: {len(nyad_charts)}")
    add_line(f"  - Before 1 PM (Last): {len(before_1pm)}")
    add_line(f"  - At/After 1 PM (Close): {len(after_1pm)}")
    add_line(f"  - Successfully processed: {len(successful)}")
    add_line(f"  - Failed/Errors: {len(failed)}")
    add_line()

    if not successful:
        add_line("No successful comparisons to report.")
        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines))
        return

    # Overall match statistics
    perfect_matches = [r for r in successful if r['match_rate'] == 100.0]
    partial_matches = [r for r in successful if 0 < r['match_rate'] < 100.0]
    no_matches = [r for r in successful if r['match_rate'] == 0.0]

    add_line("OVERALL MATCH STATISTICS (Normalized Values):")
    add_line(f"  Perfect Matches (3/3 indicators): {len(perfect_matches)} images ({len(perfect_matches)/len(successful)*100:.1f}%)")
    add_line(f"  Partial Matches (1-2/3 indicators): {len(partial_matches)} images ({len(partial_matches)/len(successful)*100:.1f}%)")
    if no_matches:
        add_line(f"  No Matches (0/3 indicators): {len(no_matches)} images ({len(no_matches)/len(successful)*100:.1f}%)")
    add_line()

    # Indicator-level accuracy
    add_line("INDICATOR-LEVEL ACCURACY:")

    indicator_names = {
        'date': 'Date',
        'symbol_daily': 'Symbol Daily',
        'last': 'Last/Close'
    }

    for key, name in indicator_names.items():
        total_found = 0
        total_matched = 0

        for result in successful:
            comparison = result['comparison']
            if key in comparison:
                data = comparison[key]
                if data['azure_found'] and data['google_found']:
                    total_found += 1
                    if data['match']:
                        total_matched += 1

        if total_found > 0:
            accuracy = total_matched / total_found * 100
            add_line(f"  {name:<15} {total_matched}/{total_found} match ({accuracy:.1f}%)")

    add_line()

    # Files with differences
    files_with_diffs = [r for r in successful if r['match_rate'] < 100.0]

    add_line("=" * 100)
    add_line(f"FILES WITH DIFFERENCES ({len(files_with_diffs)} files)")
    add_line("=" * 100)
    add_line()

    if files_with_diffs:
        for idx, result in enumerate(files_with_diffs, 1):
            comparison = result['comparison']
            last_type = comparison.get('last', {}).get('type', 'Last/Close')

            add_line(f"[{idx}] {result['file_path']}")
            add_line(f"    Timestamp: {result['timestamp'].strftime('%Y-%m-%d %H:%M:%S')} ({'Before 1 PM' if result['is_before_1pm'] else 'At/After 1 PM'})")
            add_line(f"    Looking for: {last_type}")
            add_line(f"    Match Rate: {result['match_count']}/{result['total_indicators']} ({result['match_rate']:.1f}%)")
            add_line(f"    Mismatched Indicators: {', '.join(result['mismatched_indicators'])}")
            add_line()

            # Show detailed comparison table for this file
            add_line(f"    {'Indicator':<15} {'Azure (Normalized)':<28} {'Google (Normalized)':<28} {'Match':<5}")
            add_line("    " + "-" * 80)

            for key in ['date', 'symbol_daily', 'last']:
                if key not in comparison:
                    continue

                data = comparison[key]
                name = indicator_names.get(key, key)

                azure_norm = data['azure_normalized'] or 'NOT FOUND'
                google_norm = data['google_normalized'] or 'NOT FOUND'

                # Truncate long values
                azure_display = str(azure_norm)[:26] + '..' if len(str(azure_norm)) > 28 else str(azure_norm)
                google_display = str(google_norm)[:26] + '..' if len(str(google_norm)) > 28 else str(google_norm)

                match_symbol = '✓' if data['match'] else '✗'

                add_line(f"    {name:<15} {azure_display:<28} {google_display:<28} {match_symbol:<5}")

            add_line()

    else:
        add_line("No files with differences! All indicators matched perfectly.")
        add_line()

    # Perfect matches section
    add_line("=" * 100)
    add_line(f"PERFECT MATCHES ({len(perfect_matches)} files)")
    add_line("=" * 100)
    add_line()

    if perfect_matches:
        add_line("All 3 indicators matched between Azure and Google Cloud Vision.")
        add_line()
        add_line("Files:")
        for result in perfect_matches:
            add_line(f"  - {result['file_path']}")
    else:
        add_line("No perfect matches found.")

    add_line()

    # Errors section
    if failed:
        add_line("=" * 100)
        add_line(f"ERRORS ({len(failed)} files)")
        add_line("=" * 100)
        add_line()

        for result in failed:
            add_line(f"  - {result['file_path']}")
            add_line(f"    Error: {result['error']}")
            add_line()

    # Save to file if requested
    if output_file:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        print(f"\nReport saved to: {output_file}")


def main():
    """Main function."""
    parser = argparse.ArgumentParser(
        description="Batch comparison of OCR results for NAAD/NYAD only chart images"
    )

    parser.add_argument(
        "--results-dir",
        default="results/",
        help="Root directory containing chart images (default: results/)"
    )
    parser.add_argument(
        "--output",
        help="Output file path for the report (optional)"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Verbose OCR output (shows extraction details)"
    )

    args = parser.parse_args()

    # Check dependencies
    if not AZURE_AVAILABLE or not GOOGLE_AVAILABLE:
        print("ERROR: Both Azure and Google Cloud Vision OCR must be available")
        print(f"  Azure available: {AZURE_AVAILABLE}")
        print(f"  Google available: {GOOGLE_AVAILABLE}")
        sys.exit(1)

    # Find all symbol only chart images
    print("Scanning for NAAD/NYAD only chart images...")
    patterns = [
        "NAAD only.png",
        "NYAD only.png"
    ]

    try:
        image_files = find_symbol_only_charts(args.results_dir, patterns)
    except FileNotFoundError as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    if not image_files:
        print(f"No symbol only chart images found in {args.results_dir}")
        sys.exit(1)

    print(f"Found {len(image_files)} symbol only chart images\n")

    # Process each image
    results = []
    start_time = time.time()

    for idx, (image_path, is_before_1pm, timestamp) in enumerate(image_files, 1):
        elapsed = time.time() - start_time
        avg_time_per_image = elapsed / idx if idx > 1 else 0
        remaining_images = len(image_files) - idx
        eta_seconds = avg_time_per_image * remaining_images

        # Progress indicator
        progress_msg = f"Processing {idx}/{len(image_files)}"
        if eta_seconds > 0:
            eta_min = int(eta_seconds // 60)
            eta_sec = int(eta_seconds % 60)
            progress_msg += f" | ETA: {eta_min}m {eta_sec}s"

        print(progress_msg)
        print(f"  File: {image_path.parent.name}/{image_path.name}")
        print(f"  Time: {timestamp.strftime('%Y-%m-%d %H:%M:%S')} ({'Last' if is_before_1pm else 'Close'})")

        result = process_single_image(image_path, is_before_1pm, timestamp, verbose=args.verbose)
        results.append(result)

        if result['success']:
            print(f"  ✓ Match rate: {result['match_count']}/{result['total_indicators']} ({result['match_rate']:.1f}%)")
        else:
            print(f"  ✗ Error: {result['error']}")

        print()

    # Generate report
    total_time = time.time() - start_time
    print(f"\nCompleted in {int(total_time // 60)}m {int(total_time % 60)}s")
    print("\n" + "=" * 100)
    print("GENERATING REPORT")
    print("=" * 100 + "\n")

    generate_report(results, output_file=args.output)


if __name__ == "__main__":
    main()

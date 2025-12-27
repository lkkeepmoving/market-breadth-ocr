#!/usr/bin/env python3
"""
Batch comparison of OCR results across multiple chart images.

Processes all EMA charts in the results directory and generates an aggregate
comparison report showing Azure vs Google Cloud Vision accuracy.

Usage:
    python3 batch_compare_indicators.py --results-dir results/
    python3 batch_compare_indicators.py --results-dir results/ --output batch_report.txt
    python3 batch_compare_indicators.py --results-dir results/ -v
"""

import argparse
import sys
import os
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
import time

# Import our comparison modules
try:
    from compare_ocr_services import (
        extract_key_indicators,
        compare_indicators,
        compare_results,
        AZURE_AVAILABLE,
        GOOGLE_AVAILABLE
    )
except ImportError as e:
    print(f"Error importing comparison modules: {e}")
    sys.exit(1)


def find_ema_charts(results_dir: str, patterns: List[str]) -> List[Path]:
    """
    Find all EMA chart images in the results directory.

    Args:
        results_dir: Root results directory
        patterns: List of filename patterns to match

    Returns:
        List of Path objects for matching files
    """
    results_path = Path(results_dir)
    if not results_path.exists():
        raise FileNotFoundError(f"Results directory not found: {results_dir}")

    found_files = []
    for pattern in patterns:
        # Use glob to find files recursively
        matches = list(results_path.glob(f"**/{pattern}"))
        found_files.extend(matches)

    # Sort by path for consistent ordering
    found_files.sort()

    return found_files


def process_single_image(image_path: Path, verbose: bool = False) -> Dict[str, Any]:
    """
    Process a single image and extract comparison results.

    Args:
        image_path: Path to the image file
        verbose: Print verbose OCR output

    Returns:
        Dictionary with comparison results
    """
    result = {
        'file_path': str(image_path),
        'file_name': image_path.name,
        'directory': image_path.parent.name,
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
            azure_indicators = extract_key_indicators(ocr_results["azure"], normalize=True)

        if ocr_results.get("google") and "error" not in ocr_results["google"]:
            google_indicators = extract_key_indicators(ocr_results["google"], normalize=True)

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

        for key in ['date', 'symbol_daily', 'ema_19', 'ema_39', 'close']:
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
    add_line("BATCH OCR COMPARISON REPORT - Key Trading Indicators")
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
    add_line(f"  - NAAD with EMA charts: {len(naad_charts)}")
    add_line(f"  - NYAD with EMA charts: {len(nyad_charts)}")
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
    add_line(f"  Perfect Matches (5/5 indicators): {len(perfect_matches)} images ({len(perfect_matches)/len(successful)*100:.1f}%)")
    add_line(f"  Partial Matches (1-4/5 indicators): {len(partial_matches)} images ({len(partial_matches)/len(successful)*100:.1f}%)")
    if no_matches:
        add_line(f"  No Matches (0/5 indicators): {len(no_matches)} images ({len(no_matches)/len(successful)*100:.1f}%)")
    add_line()

    # Indicator-level accuracy
    add_line("INDICATOR-LEVEL ACCURACY:")

    indicator_names = {
        'date': 'Date',
        'symbol_daily': 'Symbol Daily',
        'ema_19': 'EMA(19)',
        'ema_39': 'EMA(39)',
        'close': 'Close'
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
            add_line(f"[{idx}] {result['file_path']}")
            add_line(f"    Match Rate: {result['match_count']}/{result['total_indicators']} ({result['match_rate']:.1f}%)")
            add_line(f"    Mismatched Indicators: {', '.join(result['mismatched_indicators'])}")
            add_line()

            # Show detailed comparison table for this file
            comparison = result['comparison']

            add_line(f"    {'Indicator':<15} {'Azure (Normalized)':<28} {'Google (Normalized)':<28} {'Match':<5}")
            add_line("    " + "-" * 80)

            for key in ['date', 'symbol_daily', 'ema_19', 'ema_39', 'close']:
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
        add_line("All 5 indicators matched between Azure and Google Cloud Vision.")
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
        description="Batch comparison of OCR results for EMA chart images"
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

    # Find all EMA chart images
    print("Scanning for EMA chart images...")
    patterns = [
        "NAAD with EMA(19) and EMA(39).png",
        "NYAD with EMA(19) and EMA(39).png"
    ]

    try:
        image_files = find_ema_charts(args.results_dir, patterns)
    except FileNotFoundError as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    if not image_files:
        print(f"No EMA chart images found in {args.results_dir}")
        sys.exit(1)

    print(f"Found {len(image_files)} EMA chart images\n")

    # Process each image
    results = []
    start_time = time.time()

    for idx, image_path in enumerate(image_files, 1):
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

        result = process_single_image(image_path, verbose=args.verbose)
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

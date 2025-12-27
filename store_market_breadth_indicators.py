#!/usr/bin/env python3
"""
Market Breadth Indicators Data Collection Script

This script downloads NYAD and NAAD charts from StockCharts.com, uses both Azure
Document Intelligence and Google Cloud Vision OCR to extract key indicators,
reconciles the results, and stores them in CSV files.

Extracted indicators:
- Date (format: YYYY-MM-DD in CSV)
- EMA(19) (numeric with sign)
- EMA(39) (numeric with sign)
- NYAD/NAAD value (numeric with sign, extracted from Symbol Daily)

Sends email summary with results and chart attachments.

Usage:
    python3 store_market_breadth_indicators.py
    python3 store_market_breadth_indicators.py --dry-run  # Test without saving
"""

import os
import sys
import re
import csv
import smtplib
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, Tuple
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage

# Import OCR and downloader modules
try:
    from download_chart import StockChartsImageDownloader
    from extract_all_text import AzureOCRExtractor
    from extract_all_text_google import GoogleVisionOCRExtractor
    from compare_ocr_services import normalize_ocr_text
    from dotenv import load_dotenv
except ImportError as e:
    print(f"ERROR: Required module not found: {e}")
    print("Please ensure all dependencies are installed.")
    sys.exit(1)

# Load environment variables
load_dotenv()

# Symbol configuration with StockCharts.com URLs
SYMBOLS_CONFIG = {
    'NYAD': {
        'url': 'https://stockcharts.com/sc3/ui/?s=%24NYAD&id=p79195811454&a=676360146',
        'csv_file': 'nyad_emas.csv',
        'value_column': 'nyad'
    },
    'NAAD': {
        'url': 'https://stockcharts.com/sc3/ui/?s=%24NAAD&id=p86647197291&a=954444795',
        'csv_file': 'naad_emas.csv',
        'value_column': 'naad'
    }
}

# Email configuration (matches quantitative-trading project)
EMAIL_CONFIG = {
    'smtp_server': 'smtp.gmail.com',
    'smtp_port': 587,
    'from_address': os.getenv('GMAIL_ADDRESS', 'lkkeepmoving@gmail.com'),
    'to_address': os.getenv('GMAIL_ADDRESS', 'lkkeepmoving@gmail.com'),
    'password': os.getenv('EMAIL_PASSWORD')
}

# Directory for storing charts
CHARTS_DIR = 'stored_market_breadth_charts'


def parse_date_to_iso(date_str: str) -> Optional[str]:
    """
    Convert date from OCR format to ISO format for CSV storage.

    Examples:
        "17-Dec-2025" → "2025-12-17"
        "3-Jan-2026" → "2026-01-03"

    Args:
        date_str: Date string in format "DD-MMM-YYYY"

    Returns:
        ISO format date string "YYYY-MM-DD" or None if parsing fails
    """
    try:
        # Parse format like "17-Dec-2025"
        dt = datetime.strptime(date_str, '%d-%b-%Y')
        return dt.strftime('%Y-%m-%d')
    except ValueError:
        return None


def extract_numeric_value(text: str) -> Optional[float]:
    """
    Extract numeric value from OCR text, preserving sign.

    For EMA values, extracts the number AFTER the closing parenthesis.
    For other values, extracts the last number in the string.

    Handles normalization corner cases:
    1. Removes trailing periods: "934.00." → "934.00"
    2. Handles no-space negative: "EMA(39)-98.86" → "-98.86"
    3. Handles leading dash: "- $NAAD" (already normalized away)

    Examples:
        "EMA(19) 7.97" → 7.97
        "EMA(39) -9.23" → -9.23
        "$NAAD (Daily) -1620.00" → -1620.00
        "$NAAD (Daily) 934.00." → 934.00

    Args:
        text: Normalized OCR text containing a numeric value

    Returns:
        Extracted float value or None if not found/invalid
    """
    # For EMA values, extract the number after the closing parenthesis
    if 'EMA' in text or 'ema' in text.lower():
        # Match: EMA(19) 172.52 or EMA(39) -98.86
        match = re.search(r'EMA\s*\(\s*\d+\s*\)\s*([-+]?\d+\.?\d*)', text, re.IGNORECASE)
        if match:
            try:
                return float(match.group(1))
            except ValueError:
                return None

    # For Daily values, extract the number after "Daily)"
    if 'Daily' in text or 'daily' in text.lower():
        # Match: $NAAD (Daily) -1620.00
        match = re.search(r'Daily\s*\)\s*([-+]?\d+\.?\d*)', text, re.IGNORECASE)
        if match:
            try:
                return float(match.group(1))
            except ValueError:
                return None

    # Fallback: extract any number
    match = re.search(r'([-+]?\d+\.?\d*)', text)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


def extract_indicators_from_ocr(ocr_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract Date, EMA(19), EMA(39), and Symbol Daily from OCR text.

    Applies ALL normalization rules from compare_ocr_services.py:
    1. Date spacing: "19 - Dec - 2025" → "19-Dec-2025"
    2. Parentheses: "( Daily )" → "(Daily)", "EMA ( 19 )" → "EMA(19)"
    3. Leading dash: "- $NAAD" → "$NAAD", "-EMA(19)" → "EMA(19)"
    4. Leading symbols: "@StockCharts" → "StockCharts", "⚫EMA" → "EMA"
    5. Trailing period: "934.00." → "934.00"
    6. EMA spacing: "EMA(39)-98.86" → "EMA(39) -98.86"
    7. Multiple spaces → single space

    Args:
        ocr_result: OCR extraction result dict

    Returns:
        Dict with extracted indicators:
        {
            'date': {'raw': '17-Dec-2025', 'normalized': '17-Dec-2025', 'iso': '2025-12-17', 'found': True},
            'ema_19': {'raw': 'EMA(19) 7.97', 'normalized': 'EMA(19) 7.97', 'value': 7.97, 'found': True},
            'ema_39': {'raw': 'EMA(39) -9.23', 'normalized': 'EMA(39) -9.23', 'value': -9.23, 'found': True},
            'symbol_daily': {'raw': '$NAAD (Daily) -1620.00', 'normalized': '$NAAD (Daily) -1620.00', 'value': -1620.00, 'found': True}
        }
    """
    all_text = '\n'.join(ocr_result.get('all_text_lines', []))
    indicators = {}

    # Extract Date
    date_match = re.search(r'(\d{1,2}\s*-\s*[A-Za-z]{3}\s*-\s*\d{4})', all_text)
    if date_match:
        raw = date_match.group(1)
        normalized = normalize_ocr_text(raw)
        iso_date = parse_date_to_iso(normalized)
        indicators['date'] = {
            'raw': raw,
            'normalized': normalized,
            'iso': iso_date,
            'found': True
        }
    else:
        indicators['date'] = {'raw': None, 'normalized': None, 'iso': None, 'found': False}

    # Extract EMA(19)
    # Pattern handles: "EMA(19) 7.97", "-EMA(19) 7.97", "EMA ( 19 ) 7.97", "⚫EMA(19) 7.97"
    # IMPORTANT: This extracts the full line including the numeric value, not just the number inside parentheses
    ema19_match = re.search(r'(-?\s*[⚫@]?\s*EMA\s*\(\s*19\s*\)\s*[-+]?\d+\.?\d*)', all_text, re.IGNORECASE)
    if ema19_match:
        raw = ema19_match.group(1)
        normalized = normalize_ocr_text(raw)
        value = extract_numeric_value(normalized)
        indicators['ema_19'] = {
            'raw': raw,
            'normalized': normalized,
            'value': value,
            'found': True
        }
    else:
        indicators['ema_19'] = {'raw': None, 'normalized': None, 'value': None, 'found': False}

    # Extract EMA(39)
    # Pattern handles: "EMA(39) -9.23", "EMA(39)-98.86", "-EMA(39) -9.23"
    # IMPORTANT: This extracts the full line including the numeric value, not just the number inside parentheses
    ema39_match = re.search(r'(-?\s*[⚫@]?\s*EMA\s*\(\s*39\s*\)\s*[-+]?\d+\.?\d*)', all_text, re.IGNORECASE)
    if ema39_match:
        raw = ema39_match.group(1)
        normalized = normalize_ocr_text(raw)
        value = extract_numeric_value(normalized)
        indicators['ema_39'] = {
            'raw': raw,
            'normalized': normalized,
            'value': value,
            'found': True
        }
    else:
        indicators['ema_39'] = {'raw': None, 'normalized': None, 'value': None, 'found': False}

    # Extract Symbol Daily (e.g., "$NAAD (Daily) -1620.00")
    # Pattern handles: "$NAAD (Daily) 934.00", "- $NAAD ( Daily ) 934.00", "$NAAD (Daily) 934.00."
    symbol_match = re.search(r'(-?\s*\$\s*[A-Z]+\s*\(\s*Daily\s*\)\s*[-+]?\d+\.?\d*)', all_text, re.IGNORECASE)
    if symbol_match:
        raw = symbol_match.group(1)
        normalized = normalize_ocr_text(raw)
        value = extract_numeric_value(normalized)
        indicators['symbol_daily'] = {
            'raw': raw,
            'normalized': normalized,
            'value': value,
            'found': True
        }
    else:
        indicators['symbol_daily'] = {'raw': None, 'normalized': None, 'value': None, 'found': False}

    return indicators


def reconcile_values(azure_indicators: Dict, google_indicators: Dict, symbol: str) -> Tuple[Dict[str, Any], list]:
    """
    Reconcile extracted values between Azure and Google OCR.

    Reconciliation logic for each field:
    1. Both extracted + values match → Use the value ✓
    2. Both extracted + values differ → Use Google's value ⚠️ (with warning)
    3. Only one extracted → Use that value ⚠️ (with warning)
    4. Neither extracted → FAIL ✗

    For numeric fields (EMA, symbol value): Validate they are valid numbers
    For date field: Validate it can be parsed to ISO format

    Args:
        azure_indicators: Indicators from Azure OCR
        google_indicators: Indicators from Google OCR
        symbol: Symbol name (for error messages)

    Returns:
        Tuple of (reconciled_data, warnings):
        - reconciled_data: Dict with final values or None if any field failed
        - warnings: List of warning messages
    """
    reconciled = {}
    warnings = []

    # Process each field
    for field in ['date', 'ema_19', 'ema_39', 'symbol_daily']:
        azure_data = azure_indicators.get(field, {})
        google_data = google_indicators.get(field, {})

        azure_found = azure_data.get('found', False)
        google_found = google_data.get('found', False)

        # Determine which value to use based on reconciliation logic
        if not azure_found and not google_found:
            # Neither extracted - FAIL
            warnings.append(f"❌ {field}: Neither Azure nor Google extracted this field")
            return None, warnings

        elif azure_found and google_found:
            # Both extracted - compare normalized values
            if field == 'date':
                azure_val = azure_data.get('iso')
                google_val = google_data.get('iso')
            else:
                azure_val = azure_data.get('value')
                google_val = google_data.get('value')

            if azure_val == google_val and azure_val is not None:
                # Values match - use it ✓
                reconciled[field] = azure_val
            elif azure_val != google_val:
                # Values differ - use Google's value with warning ⚠️
                reconciled[field] = google_val
                warnings.append(
                    f"⚠️ {field}: Azure={azure_data.get('normalized')} vs "
                    f"Google={google_data.get('normalized')} → Using Google's value"
                )
            else:
                # One value is None - shouldn't happen if 'found' is True
                # Show raw values from both services for debugging
                azure_raw = azure_data.get('normalized', azure_data.get('raw', 'N/A'))
                google_raw = google_data.get('normalized', google_data.get('raw', 'N/A'))
                warnings.append(
                    f"❌ {field}: Extraction succeeded but value is None | "
                    f"Azure raw: '{azure_raw}' | Google raw: '{google_raw}'"
                )
                return None, warnings

        else:
            # Only one extracted - use it with warning ⚠️
            if azure_found:
                val = azure_data.get('iso') if field == 'date' else azure_data.get('value')
                reconciled[field] = val
                warnings.append(f"⚠️ {field}: Only Azure extracted → {azure_data.get('normalized')}")
            else:
                val = google_data.get('iso') if field == 'date' else google_data.get('value')
                reconciled[field] = val
                warnings.append(f"⚠️ {field}: Only Google extracted → {google_data.get('normalized')}")

        # Validate the final value
        if field == 'date' and reconciled[field] is None:
            # Show raw date string that failed parsing
            if azure_found:
                raw_date = azure_data.get('normalized', azure_data.get('raw', 'N/A'))
            else:
                raw_date = google_data.get('normalized', google_data.get('raw', 'N/A'))
            warnings.append(f"❌ {field}: Date parsing failed | Raw value: '{raw_date}'")
            return None, warnings
        elif field != 'date' and not isinstance(reconciled[field], (int, float)):
            # Show raw value that failed numeric validation
            if azure_found:
                raw_value = azure_data.get('normalized', azure_data.get('raw', 'N/A'))
            else:
                raw_value = google_data.get('normalized', google_data.get('raw', 'N/A'))
            warnings.append(f"❌ {field}: Invalid numeric value | Raw value: '{raw_value}' | Type: {type(reconciled[field])}")
            return None, warnings

    return reconciled, warnings


def date_exists_in_csv(csv_file: str, date: str) -> bool:
    """
    Check if a date already exists in the CSV file.

    Args:
        csv_file: Path to CSV file
        date: Date in ISO format (YYYY-MM-DD)

    Returns:
        True if date exists, False otherwise
    """
    if not os.path.exists(csv_file):
        return False

    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get('date') == date:
                return True
    return False


def append_to_csv(csv_file: str, data: Dict[str, Any], value_column: str) -> bool:
    """
    Append data to CSV file, creating with headers if doesn't exist.

    CSV structure:
    - date,ema19,ema39,nyad (for NYAD)
    - date,ema19,ema39,naad (for NAAD)

    Args:
        csv_file: Path to CSV file
        data: Reconciled data dict
        value_column: Column name for symbol value ('nyad' or 'naad')

    Returns:
        True if appended successfully, False otherwise
    """
    try:
        # Check if file exists
        file_exists = os.path.exists(csv_file)

        # Open file in append mode
        with open(csv_file, 'a', encoding='utf-8', newline='') as f:
            fieldnames = ['date', 'ema19', 'ema39', value_column]
            writer = csv.DictWriter(f, fieldnames=fieldnames)

            # Write header if new file
            if not file_exists:
                writer.writeheader()

            # Write data row
            writer.writerow({
                'date': data['date'],
                'ema19': data['ema_19'],
                'ema39': data['ema_39'],
                value_column: data['symbol_daily']
            })

        return True

    except Exception as e:
        print(f"ERROR writing to CSV: {e}")
        return False


def process_symbol(symbol: str, config: Dict, run_timestamp: str, dry_run: bool = False) -> Dict[str, Any]:
    """
    Process a single symbol: download chart, run OCR, extract indicators, save to CSV.

    Args:
        symbol: Symbol name ('NYAD' or 'NAAD')
        config: Symbol configuration dict
        run_timestamp: Timestamp string for chart directory
        dry_run: If True, don't save to CSV

    Returns:
        Dict with processing results for email report
    """
    result = {
        'symbol': symbol,
        'success': False,
        'error': None,
        'warnings': [],
        'data': None,
        'chart_path': None,
        'stockcharts_url': config['url'],
        'chart_image_url': None,
        'skipped_duplicate': False
    }

    try:
        print(f"\n{'='*80}")
        print(f"Processing {symbol}")
        print(f"{'='*80}")

        # Create chart storage directory
        charts_dir = Path(CHARTS_DIR) / run_timestamp
        charts_dir.mkdir(parents=True, exist_ok=True)
        chart_path = charts_dir / f"{symbol}_chart.png"

        # Download chart
        print(f"\n1. Downloading chart from StockCharts.com...")
        downloader = StockChartsImageDownloader(verbose=False)
        url_params = downloader.parse_stockcharts_url(config['url'])
        chart_url = downloader.build_chart_image_url(url_params)
        downloader.download_chart_image(chart_url, str(chart_path))
        print(f"   ✓ Chart saved to: {chart_path}")

        result['chart_path'] = str(chart_path)
        result['chart_image_url'] = chart_url

        # Run OCR with both services
        print(f"\n2. Running OCR with Azure Document Intelligence...")
        azure_extractor = AzureOCRExtractor(
            endpoint=os.getenv("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT"),
            api_key=os.getenv("AZURE_DOCUMENT_INTELLIGENCE_KEY")
        )
        azure_ocr = azure_extractor.extract_text_from_image(str(chart_path), verbose=False)
        print(f"   ✓ Azure extracted {len(azure_ocr['all_text_lines'])} lines")

        print(f"\n3. Running OCR with Google Cloud Vision...")
        google_extractor = GoogleVisionOCRExtractor(use_document_detection=True)
        google_ocr = google_extractor.extract_text_from_image(str(chart_path), verbose=False)
        print(f"   ✓ Google extracted {len(google_ocr['all_text_lines'])} lines")

        # Extract indicators
        print(f"\n4. Extracting indicators...")
        azure_indicators = extract_indicators_from_ocr(azure_ocr)
        google_indicators = extract_indicators_from_ocr(google_ocr)

        # Reconcile values
        print(f"\n5. Reconciling values between Azure and Google...")
        reconciled_data, warnings = reconcile_values(azure_indicators, google_indicators, symbol)

        result['warnings'] = warnings

        if reconciled_data is None:
            result['error'] = "Failed to extract all required indicators"
            print(f"   ✗ Reconciliation failed - missing required fields")
            return result

        result['data'] = reconciled_data
        print(f"   ✓ Reconciled data:")
        print(f"     Date: {reconciled_data['date']}")
        print(f"     EMA(19): {reconciled_data['ema_19']}")
        print(f"     EMA(39): {reconciled_data['ema_39']}")
        print(f"     {config['value_column'].upper()}: {reconciled_data['symbol_daily']}")

        # Check for duplicate date
        csv_file = config['csv_file']
        if date_exists_in_csv(csv_file, reconciled_data['date']):
            result['skipped_duplicate'] = True
            print(f"\n6. Date {reconciled_data['date']} already exists in {csv_file} - skipping")
            result['success'] = True
            return result

        # Save to CSV
        if not dry_run:
            print(f"\n6. Saving to CSV: {csv_file}...")
            if append_to_csv(csv_file, reconciled_data, config['value_column']):
                print(f"   ✓ Data appended successfully")
                result['success'] = True
            else:
                result['error'] = "Failed to write to CSV"
                print(f"   ✗ CSV write failed")
        else:
            print(f"\n6. DRY-RUN mode - skipping CSV save")
            result['success'] = True

    except Exception as e:
        result['error'] = str(e)
        print(f"\n✗ ERROR: {e}")

    return result


def send_email_report(results: Dict[str, Any], run_timestamp: str) -> bool:
    """
    Send email report with executive summary and chart attachments.

    Email includes:
    - Success/failure summary
    - Data inserted to CSV
    - Any warnings or errors
    - StockCharts.com URLs
    - Chart image URLs
    - Inline chart images

    Args:
        results: Dict with results from both symbols
        run_timestamp: Timestamp string

    Returns:
        True if email sent successfully
    """
    try:
        # Build email subject
        nyad_success = results['NYAD']['success']
        naad_success = results['NAAD']['success']

        if nyad_success and naad_success:
            subject = f"✅ Market Breadth Indicators Updated - {datetime.now().strftime('%Y-%m-%d')}"
        else:
            subject = f"⚠️ Market Breadth Indicators - Issues Detected - {datetime.now().strftime('%Y-%m-%d')}"

        # Build HTML email body
        html = build_email_html(results, run_timestamp)

        # Create message
        msg = MIMEMultipart('related')
        msg['From'] = EMAIL_CONFIG['from_address']
        msg['To'] = EMAIL_CONFIG['to_address']
        msg['Subject'] = subject

        # Attach HTML body
        msg.attach(MIMEText(html, 'html'))

        # Attach charts as inline images
        for symbol in ['NYAD', 'NAAD']:
            chart_path = results[symbol].get('chart_path')
            if chart_path and os.path.exists(chart_path):
                with open(chart_path, 'rb') as f:
                    img = MIMEImage(f.read())
                    filename = f"{symbol}_chart.png"
                    img.add_header('Content-ID', f'<{filename}>')
                    img.add_header('Content-Disposition', 'inline', filename=filename)
                    msg.attach(img)

        # Send email
        with smtplib.SMTP(EMAIL_CONFIG['smtp_server'], EMAIL_CONFIG['smtp_port']) as server:
            server.starttls()
            server.login(EMAIL_CONFIG['from_address'], EMAIL_CONFIG['password'])
            server.send_message(msg)

        print(f"\n✓ Email report sent to {EMAIL_CONFIG['to_address']}")
        return True

    except Exception as e:
        print(f"\n✗ Failed to send email: {e}")
        return False


def build_email_html(results: Dict[str, Any], run_timestamp: str) -> str:
    """
    Build HTML email body with formatting.

    Args:
        results: Processing results for both symbols
        run_timestamp: Timestamp string

    Returns:
        HTML string
    """
    html = """
<html>
<head>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background-color: #f5f5f5;
            margin: 0;
            padding: 20px;
        }
        .container {
            max-width: 900px;
            margin: 0 auto;
            background-color: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        h1 {
            color: #2c3e50;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
        }
        h2 {
            color: #34495e;
            margin-top: 25px;
            border-bottom: 2px solid #ecf0f1;
            padding-bottom: 5px;
        }
        .summary-box {
            background-color: #ecf0f1;
            padding: 15px;
            border-radius: 5px;
            margin: 15px 0;
        }
        .success-box {
            background-color: #d4edda;
            border: 2px solid #28a745;
            padding: 15px;
            border-radius: 5px;
            margin: 15px 0;
        }
        .warning-box {
            background-color: #fff3cd;
            border: 2px solid #ffc107;
            padding: 15px;
            border-radius: 5px;
            margin: 15px 0;
        }
        .error-box {
            background-color: #f8d7da;
            border: 2px solid #dc3545;
            padding: 15px;
            border-radius: 5px;
            margin: 15px 0;
        }
        .data-table {
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
        }
        .data-table th, .data-table td {
            padding: 10px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }
        .data-table th {
            background-color: #3498db;
            color: white;
        }
        .chart-img {
            max-width: 100%;
            height: auto;
            margin: 15px 0;
            border: 1px solid #ddd;
            border-radius: 4px;
        }
        .url-link {
            color: #3498db;
            word-break: break-all;
        }
        .footer {
            margin-top: 30px;
            padding-top: 20px;
            border-top: 2px solid #ecf0f1;
            color: #7f8c8d;
            font-size: 12px;
        }
    </style>
</head>
<body>
    <div class="container">
"""

    html += f"<p style='margin: 5px 0;'><strong>Run Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>\n"

    # Process each symbol: data + chart together
    for symbol in ['NYAD', 'NAAD']:
        result = results[symbol]

        html += f"<h2 style='margin-top: 30px; margin-bottom: 10px;'>{symbol}</h2>\n"

        # Data table for this symbol
        html += "<table class='data-table' style='margin: 10px 0;'>\n"
        html += "<tr><th>Status</th><th>Date</th><th>EMA(19)</th><th>EMA(39)</th><th>Value</th></tr>\n"

        if result['success'] and result['data']:
            status = "✅ Saved" if not result['skipped_duplicate'] else "⚠️ Duplicate"
            html += f"<tr>"
            html += f"<td>{status}</td>"
            html += f"<td>{result['data']['date']}</td>"
            html += f"<td>{result['data']['ema_19']}</td>"
            html += f"<td>{result['data']['ema_39']}</td>"
            html += f"<td>{result['data']['symbol_daily']}</td>"
            html += f"</tr>\n"
        else:
            html += f"<tr>"
            html += f"<td>❌ Failed</td>"
            html += f"<td colspan='4'>{result.get('error', 'Unknown error')}</td>"
            html += f"</tr>\n"

        html += "</table>\n"

        # Warnings for this symbol (if any)
        if result['warnings']:
            html += "<div class='warning-box' style='margin: 10px 0; padding: 10px;'>\n"
            html += "<p style='margin: 0 0 5px 0;'><strong>⚠️ Warnings:</strong></p>\n"
            html += "<ul style='margin: 0; padding-left: 20px;'>\n"
            for warning in result['warnings']:
                html += f"<li>{warning}</li>\n"
            html += "</ul>\n"
            html += "</div>\n"

        # Chart image for this symbol
        if result['chart_path']:
            html += f"<img src='cid:{symbol}_chart.png' class='chart-img' alt='{symbol} Chart' style='margin-top: 10px;' />\n"

    # Footer
    html += "<div class='footer'>\n"
    html += "<p>🤖 Generated by Market Breadth Indicators Collection Script</p>\n"
    html += f"<p>Charts saved to: {CHARTS_DIR}/{run_timestamp}/</p>\n"
    html += "</div>\n"

    html += """
    </div>
</body>
</html>
"""

    return html


def main():
    """Main execution function."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Collect and store market breadth indicators (NYAD/NAAD)"
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help="Test mode - don't save to CSV"
    )

    args = parser.parse_args()

    print("="*80)
    print("Market Breadth Indicators Data Collection")
    print("="*80)
    print(f"Mode: {'DRY-RUN (no CSV saves)' if args.dry_run else 'PRODUCTION'}")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*80)

    # Check credentials
    if not EMAIL_CONFIG['password']:
        print("\n⚠️ WARNING: EMAIL_PASSWORD not set in environment")
        print("Email report will not be sent")

    # Generate run timestamp
    run_timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    # Process both symbols
    results = {}
    for symbol, config in SYMBOLS_CONFIG.items():
        results[symbol] = process_symbol(symbol, config, run_timestamp, dry_run=args.dry_run)

    # Send email report
    print(f"\n{'='*80}")
    print("Sending Email Report")
    print(f"{'='*80}")

    if EMAIL_CONFIG['password']:
        send_email_report(results, run_timestamp)
    else:
        print("⚠️ Skipping email (EMAIL_PASSWORD not configured)")

    # Final summary
    print(f"\n{'='*80}")
    print("FINAL SUMMARY")
    print(f"{'='*80}")
    for symbol in ['NYAD', 'NAAD']:
        status = "✅ SUCCESS" if results[symbol]['success'] else "❌ FAILED"
        print(f"{symbol}: {status}")
        if results[symbol]['error']:
            print(f"  Error: {results[symbol]['error']}")

    print(f"\nCharts saved to: {CHARTS_DIR}/{run_timestamp}/")
    print("="*80)


if __name__ == "__main__":
    main()

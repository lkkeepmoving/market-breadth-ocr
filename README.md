# StockCharts OCR Scraper

Universal OCR-based scraper to extract Close prices from StockCharts.com chart images.

## Overview

This tool bypasses StockCharts' anti-scraping protection by:
1. Downloading the chart image from StockCharts pages
2. Using OCR (Tesseract) to extract text from the image
3. Parsing the OHLC (Open, High, Low, Close) data to return the Close price

## Requirements

- Python 3.9+
- Tesseract OCR engine
- Required Python packages (see requirements.txt)

## Setup

1. Install Python dependencies:
   ```bash
   pip3 install -r requirements.txt
   ```

2. Install Tesseract OCR:
   ```bash
   # macOS
   brew install tesseract

   # Ubuntu/Debian
   sudo apt-get install tesseract-ocr

   # Windows
   # Download from: https://github.com/UB-Mannheim/tesseract/wiki
   ```

## Usage

### Extract by Symbol
```bash
# Extract Close price for $NYAD
python3 stockcharts_scraper.py --symbol NYAD

# Extract Close price for $NAAD
python3 stockcharts_scraper.py --symbol NAAD
```

### Extract by Full URL
```bash
python3 stockcharts_scraper.py --url "https://stockcharts.com/h-sc/ui?s=$SYMBOL&p=D&..."
```

### Help
```bash
python3 stockcharts_scraper.py --help
```

## Example Output

```
$ python3 stockcharts_scraper.py --symbol NYAD
============================================================
StockCharts OCR Scraper - Symbol: $NYAD
============================================================
Fetching: https://stockcharts.com/h-sc/ui?s=$NYAD&p=D&...
Chart image: https://stockcharts.com/c-sc/sc?s=%24NYAD&...
Downloaded chart: temp_chart.png
✅ Found Close price: -730.00

🎯 SUCCESS: $NYAD Close Price = $-730.00
```

## Files

- `stockcharts_scraper.py` - Universal OCR-based scraper
- `requirements.txt` - Python dependencies
- `README.md` - This documentation

## Notes

- Works with any StockCharts symbol using the standard URL template
- Handles both positive and negative Close prices
- Automatically cleans up temporary chart images
- Robust error handling for network issues and OCR failures
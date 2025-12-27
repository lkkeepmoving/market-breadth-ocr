# Legacy Scrapers

This folder contains experimental and older versions of the StockCharts scraper scripts.

## Files

- **stockcharts_scraper.py** - Original scraper implementation
- **stockcharts_scraper_best.py** - Enhanced version with improved accuracy
- **stockcharts_scraper_cloud.py** - Cloud-based OCR version
- **stockcharts_scraper_reliable.py** - Reliability-focused implementation
- **stockcharts_scraper_ultimate.py** - Multi-engine OCR version (Google Vision, Azure, Tesseract, EasyOCR, PaddleOCR)

## Current Active Scripts

The project currently uses:
- **download_chart.py** - Main chart downloader (used by cron jobs)
- **extract_all_text.py** - Azure Document Intelligence OCR extractor

## Note

These legacy scripts are kept for reference but are not actively maintained. They demonstrate various OCR approaches and scraping strategies that were explored during development.

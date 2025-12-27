# OCR Project Summary

## Project Structure

```
ocr/
├── extract_all_text.py          # Azure OCR text extractor
├── extract_all_text_google.py   # Google Cloud Vision OCR extractor
├── compare_ocr_services.py      # Compare Azure vs Google results
├── download_chart.py             # Chart image downloader
├── manage_cron.sh                # Cron job management
├── setup_cron.sh                 # Cron job setup
├── stockcharts_cron.txt          # Cron schedule config
├── chart_urls.txt                # URLs to download
├── requirements.txt              # Python dependencies (updated)
├── AZURE_OCR_SETUP.md           # NEW: Azure setup guide
├── CRON_SETUP.md                 # Cron setup documentation
├── QUICKSTART.md                 # Quick start guide
├── README.md                     # Project README
├── .gitignore                    # Git ignore rules
├── legacy_scrapers/              # NEW: Organized legacy scripts
│   ├── README.md                 # Legacy scripts documentation
│   ├── stockcharts_scraper.py
│   ├── stockcharts_scraper_best.py
│   ├── stockcharts_scraper_cloud.py
│   ├── stockcharts_scraper_reliable.py
│   └── stockcharts_scraper_ultimate.py
├── results/                      # Downloaded chart images (timestamped)
│   └── 20251219_230728/
│       ├── NAAD only.png
│       ├── NYAD only.png
│       └── ...
└── logs/                         # Cron job logs
    └── cron.log
```

## What Changed Today (Dec 25, 2025)

### 1. Created New Azure OCR Script
- **File**: `extract_all_text.py`
- **Purpose**: Extract ALL text from stock chart images using Azure Document Intelligence
- **Features**:
  - Single image or batch directory processing
  - Text output with confidence scores and bounding boxes
  - JSON or TXT output formats
  - Detailed verbose mode

### 2. Organized Legacy Scrapers
- Moved 5 experimental scraper scripts to `legacy_scrapers/` folder:
  - `stockcharts_scraper.py`
  - `stockcharts_scraper_best.py`
  - `stockcharts_scraper_cloud.py`
  - `stockcharts_scraper_reliable.py`
  - `stockcharts_scraper_ultimate.py`
- Added `legacy_scrapers/README.md` for documentation
- These were different OCR experiments, no longer actively used

### 3. Updated Dependencies
- Added Azure Document Intelligence packages to `requirements.txt`:
  - `azure-ai-formrecognizer>=3.3.3`
  - `azure-core>=1.30.2`
- Reorganized with clear comments for active vs legacy dependencies

### 4. Documentation
- Created `AZURE_OCR_SETUP.md` with complete setup instructions
- Includes Azure resource creation, credential setup, and usage examples

## Active Scripts

### 1. Chart Downloading (Automated)
```bash
# Managed by cron jobs (runs Mon-Fri at scheduled times)
./manage_cron.sh status   # Check cron status
./manage_cron.sh logs     # View logs
./manage_cron.sh test     # Manual test run
```

### 2. OCR Text Extraction (New - Manual)
```bash
# Single image
python3 extract_all_text.py --image "results/20251219_230728/NAAD only.png" -v

# Batch processing
python3 extract_all_text.py --dir "results/20251219_230728" -v

# Save to file
python3 extract_all_text.py --image "chart.png" --output results.txt
```

## Setup Required for OCR

You need to set Azure credentials before using `extract_all_text.py`:

```bash
export AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT='https://your-resource.cognitiveservices.azure.com/'
export AZURE_DOCUMENT_INTELLIGENCE_KEY='your-api-key'
```

See `AZURE_OCR_SETUP.md` for detailed instructions.

## Data Flow

1. **Cron jobs** → Run `download_chart.py` at scheduled times
2. **download_chart.py** → Downloads charts from URLs in `chart_urls.txt`
3. **Charts saved** → `results/YYYYMMDD_HHMMSS/` with descriptive names
4. **OCR extraction** → Run `extract_all_text.py` manually on saved charts
5. **Text output** → Console display or save to file

## Next Steps

1. Set up Azure Document Intelligence credentials (see `AZURE_OCR_SETUP.md`)
2. Test OCR on your collected chart images
3. Consider automating OCR extraction if needed
4. Analyze extracted text for trading signals

## Reference Projects

- **Azure OCR Reference**: `/Users/kailu/Desktop/Projects/azure-ocr/`
  - Contains original `extract_close_price.py` script
  - Similar Azure setup with focus on extracting specific "Close" price

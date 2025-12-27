# Market Breadth Indicators - Complete Guide

## Overview

The [store_market_breadth_indicators.py](store_market_breadth_indicators.py) script automatically collects NYAD and NAAD market breadth indicators daily by:

1. Downloading charts from StockCharts.com
2. Running dual OCR (Azure + Google Cloud Vision) for higher confidence
3. Extracting Date, EMA(19), EMA(39), and symbol daily values
4. Reconciling values between OCR services
5. Storing data in CSV files
6. Sending email reports with charts attached

## Prerequisites

### 1. Install Dependencies

All required packages are in [requirements.txt](requirements.txt):

```bash
pip3 install -r requirements.txt
```

### 2. Set Up Environment Variables

Create a `.env` file in the project directory:

```bash
# Azure Document Intelligence
AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT=https://your-resource.cognitiveservices.azure.com/
AZURE_DOCUMENT_INTELLIGENCE_KEY=your-azure-key

# Google Cloud Vision (uses Application Default Credentials)
# Run: gcloud auth application-default login

# Email (Gmail)
GMAIL_ADDRESS=your.email@gmail.com
EMAIL_PASSWORD=your-app-password
```

**Note:** For Gmail, you need to generate an [App Password](https://support.google.com/accounts/answer/185833) (not your regular password).

### 3. Authenticate Google Cloud

```bash
gcloud auth application-default login
```

## Usage

### Test Mode (Recommended First Run)

Test without saving to CSV:

```bash
python3 store_market_breadth_indicators.py --dry-run
```

This will:
- Download charts
- Run OCR extraction
- Show reconciled data
- Send email report
- **NOT** save to CSV

### Production Mode

Run normally to save data:

```bash
python3 store_market_breadth_indicators.py
```

## Output Files

### CSV Files

Two files are created/updated:

- **nyad_emas.csv** - NYAD data with columns: `date,ema19,ema39,nyad`
- **naad_emas.csv** - NAAD data with columns: `date,ema19,ema39,naad`

Dates are stored in ISO format (YYYY-MM-DD) for easy sorting and querying.

### Chart Storage

Charts are saved to timestamped directories:

```
stored_charts/
├── 20251226_143022/
│   ├── NYAD_chart.png
│   └── NAAD_chart.png
└── 20251227_093015/
    ├── NYAD_chart.png
    └── NAAD_chart.png
```

## Email Report

The script sends an HTML email report containing:

- ✅ Success/failure status for each symbol
- 📊 Extracted data inserted to CSV
- ⚠️ Warnings (e.g., OCR discrepancies)
- ❌ Errors (if any)
- 🔗 StockCharts.com URLs
- 🔗 Chart image URLs
- 📈 Inline chart images

## Data Reconciliation Logic

For each field (Date, EMA(19), EMA(39), Symbol Daily):

1. **Both OCR services extracted + values match** → Use the value ✅
2. **Both extracted + values differ** → Use Google's value ⚠️ (email warning)
3. **Only one service extracted** → Use that value ⚠️ (email warning)
4. **Neither service extracted** → FAIL ❌ (skip entire chart)

## Text Normalization

The script applies comprehensive normalization rules to handle OCR formatting differences:

- **Date spacing:** "19 - Dec - 2025" → "19-Dec-2025"
- **Parentheses:** "EMA ( 19 )" → "EMA(19)"
- **Leading symbols:** "-EMA(19)" → "EMA(19)", "⚫EMA" → "EMA"
- **Trailing periods:** "934.00." → "934.00"
- **EMA spacing:** "EMA(39)-98.86" → "EMA(39) -98.86"

See [TEXT_NORMALIZATION_GUIDE.md](TEXT_NORMALIZATION_GUIDE.md) for full details.

## Duplicate Detection

The script checks CSV files before inserting. If the date already exists:

- ⚠️ Shows warning in email
- ✅ Skips insertion (no duplicates)
- ✅ Still counts as successful run

## Scheduled Execution

### Set Up Daily Cron Job

Edit crontab:

```bash
crontab -e
```

Add this line to run daily at 6:00 PM:

```bash
0 18 * * * cd /Users/kailu/Desktop/Projects/ocr && /usr/local/bin/python3 store_market_breadth_indicators.py >> /Users/kailu/Desktop/Projects/ocr/cron.log 2>&1
```

Verify cron job:

```bash
crontab -l
```

See [CRON_SETUP.md](CRON_SETUP.md) for detailed cron configuration guide.

## Troubleshooting

### "EMAIL_PASSWORD not set"

You forgot to create an App Password or set it in `.env`. The script will still run but won't send email.

### "Neither Azure nor Google extracted this field"

OCR failed to find a required field. Check:
- Chart image quality
- StockCharts.com URL is correct
- Chart contains all expected indicators

### "Values differ between Azure and Google"

The OCR services extracted different values (e.g., Azure sees "7.97", Google sees "7.96"). The script:
- Uses Google's value
- Sends warning in email for your review

### "Date already exists in CSV"

This date was already inserted. The script:
- Skips insertion
- Shows warning in email
- Still marks run as successful

## Example Output

### Console Output

```
================================================================================
Market Breadth Indicators Data Collection
================================================================================
Mode: PRODUCTION
Time: 2025-12-26 18:00:03
================================================================================

================================================================================
Processing NYAD
================================================================================

1. Downloading chart from StockCharts.com...
   ✓ Chart saved to: stored_charts/20251226_180003/NYAD_chart.png

2. Running OCR with Azure Document Intelligence...
   ✓ Azure extracted 47 lines

3. Running OCR with Google Cloud Vision...
   ✓ Google extracted 52 lines

4. Extracting indicators...

5. Reconciling values between Azure and Google...
   ✓ Reconciled data:
     Date: 2025-12-17
     EMA(19): 7.97
     EMA(39): -9.23
     NYAD: -1620.0

6. Saving to CSV: nyad_emas.csv...
   ✓ Data appended successfully

================================================================================
Processing NAAD
================================================================================
[Similar output for NAAD...]

================================================================================
Sending Email Report
================================================================================
✓ Email report sent to kai.lu.purdue@gmail.com

================================================================================
FINAL SUMMARY
================================================================================
NYAD: ✅ SUCCESS
NAAD: ✅ SUCCESS

Charts saved to: stored_charts/20251226_180003/
================================================================================
```

### CSV Output (nyad_emas.csv)

```csv
date,ema19,ema39,nyad
2025-12-17,7.97,-9.23,-1620.0
2025-12-18,12.34,-5.67,850.0
```

## Data Sources

- **NYAD:** https://stockcharts.com/sc3/ui/?s=%24NYAD&id=p79195811454&a=676360146
- **NAAD:** https://stockcharts.com/sc3/ui/?s=%24NAAD&id=p86647197291&a=954444795

## Related Files

- [store_market_breadth_indicators.py](store_market_breadth_indicators.py) - Main script
- [TEXT_NORMALIZATION_GUIDE.md](TEXT_NORMALIZATION_GUIDE.md) - Normalization rules explained
- [compare_ocr_services.py](compare_ocr_services.py) - OCR comparison tool
- [download_chart.py](download_chart.py) - Chart downloader
- [extract_all_text.py](extract_all_text.py) - Azure OCR extractor
- [extract_all_text_google.py](extract_all_text_google.py) - Google OCR extractor

## Next Steps

1. **Test with dry-run:** `python3 store_market_breadth_indicators.py --dry-run`
2. **Review email report** to verify formatting and data
3. **Run production mode** to create CSV files
4. **Set up cron job** for daily automated execution
5. **Monitor email reports** for warnings/errors

---

**Questions or issues?** Check the logs and email reports for detailed diagnostic information.

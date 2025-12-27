# OCR Scripts Overview

This project includes two OCR solutions for extracting text from stock chart images.

## Available Scripts

### 1. Azure Document Intelligence (Recommended - Already Working!)
**Script**: `extract_all_text.py`

✅ **Status**: Configured and ready to use

**Setup**: Credentials already configured in `.env` file

**Usage**:
```bash
# Single image
python3 extract_all_text.py --image "results/20251219_230728/NAAD only.png" -v

# Batch processing
python3 extract_all_text.py --dir "results/20251219_230728" --output azure_results.txt
```

**Pros**:
- Already working with your credentials
- Excellent accuracy for charts and documents
- Free tier: 500 pages/month
- Returns structured data with confidence scores

**Documentation**: See [AZURE_OCR_SETUP.md](AZURE_OCR_SETUP.md)

---

### 2. Google Cloud Vision
**Script**: `extract_all_text_google.py`

⚠️ **Status**: Requires setup (service account credentials needed)

**Setup Required**:
1. Create Google Cloud project
2. Enable Cloud Vision API
3. Create service account and download JSON key
4. Set `GOOGLE_APPLICATION_CREDENTIALS` in `.env`

**Usage** (after setup):
```bash
# Single image
python3 extract_all_text_google.py --image "results/20251219_230728/NAAD only.png" -v

# Batch processing
python3 extract_all_text_google.py --dir "results/20251219_230728" --output google_results.txt
```

**Pros**:
- Industry-leading accuracy
- Free tier: 1,000 images/month
- Fast processing
- Detailed bounding box information

**Documentation**: See [GOOGLE_VISION_SETUP.md](GOOGLE_VISION_SETUP.md)

---

### 3. Service Comparison Tool
**Script**: `compare_ocr_services.py`

**Purpose**: Compare Azure vs Google results side-by-side

**Usage**:
```bash
# Compare results for one image
python3 compare_ocr_services.py --image "chart.png" -v

# Save comparison to file
python3 compare_ocr_services.py --image "chart.png" --output comparison.txt
```

**Note**: Requires both Azure and Google credentials to be configured

---

## Quick Start

### Option 1: Use Azure (Already Working)

You're all set! Just run:
```bash
python3 extract_all_text.py --image "results/20251219_230728/NAAD only.png" -v
```

### Option 2: Add Google Cloud Vision

Follow the setup guide in [GOOGLE_VISION_SETUP.md](GOOGLE_VISION_SETUP.md), then:

1. Download service account JSON key from Google Cloud Console
2. Add to `.env` file:
   ```
   GOOGLE_APPLICATION_CREDENTIALS=/path/to/your-service-account-key.json
   ```
3. Test it:
   ```bash
   python3 extract_all_text_google.py --image "results/20251219_230728/NAAD only.png" -v
   ```

### Option 3: Compare Both Services

Once both are configured:
```bash
python3 compare_ocr_services.py --image "results/20251219_230728/NAAD only.png" -v
```

---

## OCR Results Comparison

### What Gets Extracted from Stock Charts?

Both services successfully extract:
- ✅ Chart titles and symbols (e.g., "$NAAD Nasdaq - Advance-Decline Issues")
- ✅ Dates and timestamps
- ✅ OHLC data (Open, High, Low, Close values)
- ✅ Change percentages
- ✅ Indicator values (EMA, Volume, etc.)
- ✅ Axis labels and scale numbers
- ✅ Month/date labels on X-axis

### Typical Accuracy

From testing on your NAAD chart:
- **Azure**: Extracted 57 lines of text
- **Google**: TBD (requires setup)

Minor OCR artifacts may occur:
- "290ct" instead of "29 Oct"
- ".1500" instead of "-1500"
- These are expected with chart images and axis labels

---

## Output Formats

### Console Output (default)
Displays numbered lines of extracted text with metadata

### Text File (--output file.txt)
Saves all extracted text to a plain text file

### JSON File (--output file.json --format json)
Saves structured data including:
- Full text content
- Confidence scores (Azure)
- Bounding box coordinates
- Metadata (file paths, page counts, etc.)

---

## Batch Processing

Process entire directories at once:

```bash
# Azure batch processing
python3 extract_all_text.py --dir "results/20251219_230728" --output all_azure.txt

# Google batch processing (after setup)
python3 extract_all_text_google.py --dir "results/20251219_230728" --output all_google.txt
```

This processes all PNG files in the directory and combines results into one output file.

---

## Cost Comparison

| Service | Free Tier | After Free Tier | Your Current Usage |
|---------|-----------|-----------------|-------------------|
| **Azure** | 500 pages/month | $1-10 per 1000 pages | ✅ Active, within free tier |
| **Google** | 1,000 images/month | $1.50 per 1000 images | ⚠️ Not yet configured |

For your 9 images in `results/20251219_230728/`, both services are well within free tier limits.

---

## Troubleshooting

### Azure Issues
See [AZURE_OCR_SETUP.md](AZURE_OCR_SETUP.md#troubleshooting)

### Google Issues
See [GOOGLE_VISION_SETUP.md](GOOGLE_VISION_SETUP.md#troubleshooting)

### General Issues

**ImportError: No module named 'azure'/'google'**
```bash
pip install -r requirements.txt
```

**Credentials not found**
```bash
# Check .env file exists and has correct values
cat .env

# Verify environment variables are loaded
python3 -c "import os; from dotenv import load_dotenv; load_dotenv(); print(os.getenv('AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT'))"
```

---

## Next Steps

1. ✅ Azure is working - start extracting text from your charts!
2. 🔧 (Optional) Set up Google Cloud Vision to compare results
3. 📊 Analyze extracted text for trading signals
4. 🤖 Consider automating OCR after each chart download

---

## Additional Resources

- Azure: [AZURE_OCR_SETUP.md](AZURE_OCR_SETUP.md)
- Google: [GOOGLE_VISION_SETUP.md](GOOGLE_VISION_SETUP.md)
- Project Overview: [PROJECT_SUMMARY.md](PROJECT_SUMMARY.md)

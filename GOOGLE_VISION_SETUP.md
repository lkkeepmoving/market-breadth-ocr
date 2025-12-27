# Google Cloud Vision OCR Setup Guide

This guide helps you set up Google Cloud Vision API for extracting text from stock chart images.

## Prerequisites

1. Google Cloud account (free trial available with $300 credit)
2. A Google Cloud project

## Step 1: Create a Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Click "Select a project" at the top
3. Click "New Project"
4. Enter project name (e.g., "stockcharts-ocr")
5. Click "Create"

## Step 2: Enable Cloud Vision API

1. In the Google Cloud Console, go to "APIs & Services" > "Library"
2. Search for "Cloud Vision API"
3. Click on it and click "Enable"
4. Wait for the API to be enabled

## Step 3: Create a Service Account

1. Go to "IAM & Admin" > "Service Accounts"
2. Click "Create Service Account"
3. Enter details:
   - **Name**: e.g., "ocr-service-account"
   - **Description**: "Service account for OCR text extraction"
4. Click "Create and Continue"
5. Grant role: Select "Cloud Vision" > "Cloud Vision API User"
6. Click "Continue", then "Done"

## Step 4: Create and Download Service Account Key

1. In the Service Accounts list, find your newly created account
2. Click on the account email
3. Go to the "Keys" tab
4. Click "Add Key" > "Create new key"
5. Select "JSON" format
6. Click "Create"
7. The JSON key file will download automatically
8. **IMPORTANT**: Save this file securely. It contains credentials to access your Google Cloud project.

### Recommended: Move the key to a secure location
```bash
# Create a credentials directory (if you don't have one)
mkdir -p ~/.config/gcloud

# Move the downloaded key file
mv ~/Downloads/your-project-name-xxxxx.json ~/.config/gcloud/stockcharts-ocr-credentials.json

# Secure the file permissions
chmod 600 ~/.config/gcloud/stockcharts-ocr-credentials.json
```

## Step 5: Set Environment Variable

### Option A: Add to .env file (Recommended)

Add to your `.env` file:
```bash
GOOGLE_APPLICATION_CREDENTIALS=/Users/kailu/.config/gcloud/stockcharts-ocr-credentials.json
```

### Option B: Add to shell profile

Add to `~/.zshrc` or `~/.bash_profile`:
```bash
export GOOGLE_APPLICATION_CREDENTIALS="/Users/kailu/.config/gcloud/stockcharts-ocr-credentials.json"
```

Then reload:
```bash
source ~/.zshrc  # or source ~/.bash_profile
```

### Option C: Temporary (for testing)
```bash
export GOOGLE_APPLICATION_CREDENTIALS="/path/to/your-service-account-key.json"
```

## Step 6: Install Dependencies

```bash
pip install google-cloud-vision
```

Or install all project dependencies:
```bash
pip install -r requirements.txt
```

## Step 7: Test the Setup

Run the extraction script on a test image:

```bash
python3 extract_all_text_google.py --image "/Users/kailu/Desktop/Projects/ocr/results/20251219_230728/NAAD only.png" -v
```

Expected output:
```
Analyzing: /Users/kailu/Desktop/Projects/ocr/results/20251219_230728/NAAD only.png
  [1] $NAAD
  [2] Nasdaq
  [3] -
  [4] Advance-Decline
  ...

================================================================================
EXTRACTION RESULTS: NAAD only.png
================================================================================

Total lines extracted: 45
Total text blocks: 120

--------------------------------------------------------------------------------
ALL EXTRACTED TEXT:
--------------------------------------------------------------------------------
  1. $NAAD Nasdaq - Advance-Decline Issues INDX
  2. 19-Dec-2025
  ...
```

## Usage Examples

### Single Image
```bash
# Extract and display in terminal
python3 extract_all_text_google.py --image "path/to/chart.png" -v

# Save to text file
python3 extract_all_text_google.py --image "path/to/chart.png" --output results.txt

# Save to JSON with position data
python3 extract_all_text_google.py --image "path/to/chart.png" --output results.json --format json --show-positions
```

### Batch Processing
```bash
# Process all PNG files in a directory
python3 extract_all_text_google.py --dir "results/20251219_230728" -v

# Process and save all results to a single file
python3 extract_all_text_google.py --dir "results/20251219_230728" --output google_results.txt
```

## Comparing with Azure

You can compare results from both services:

```bash
# Azure extraction
python3 extract_all_text.py --image "chart.png" --output azure_results.txt

# Google extraction
python3 extract_all_text_google.py --image "chart.png" --output google_results.txt

# Compare
diff azure_results.txt google_results.txt
```

## Troubleshooting

### Error: "GOOGLE_APPLICATION_CREDENTIALS environment variable is not set"
- Make sure the environment variable is set correctly
- Verify with: `echo $GOOGLE_APPLICATION_CREDENTIALS`
- Check that the .env file is in the project root

### Error: "Credentials file not found"
- Verify the path in GOOGLE_APPLICATION_CREDENTIALS exists
- Check file permissions: `ls -l $GOOGLE_APPLICATION_CREDENTIALS`

### Error: "PermissionDenied" or "API not enabled"
- Ensure Cloud Vision API is enabled in your project
- Verify your service account has "Cloud Vision API User" role

### Error: "google-cloud-vision is not installed"
- Install it: `pip install google-cloud-vision`

## Pricing

### Free Tier
- **First 1,000 units/month**: FREE
- Each image typically counts as 1 unit for text detection

### After Free Tier
- **1,001 - 5,000,000 units/month**: $1.50 per 1,000 units
- **5,000,001+ units/month**: $0.60 per 1,000 units

For stock chart images, each image = 1 unit, so:
- First 1,000 images/month: FREE
- Next 1,000 images: ~$1.50

See [Google Cloud Vision Pricing](https://cloud.google.com/vision/pricing) for details.

## Security Best Practices

1. **Never commit credentials to git**
   - The .env file and *.json are already in .gitignore
   - Double-check before pushing: `git status`

2. **Restrict service account permissions**
   - Only grant "Cloud Vision API User" role
   - Don't use overly permissive roles like "Owner" or "Editor"

3. **Rotate keys periodically**
   - Create new service account keys every 90 days
   - Delete old keys after rotation

4. **Monitor usage**
   - Check Google Cloud Console > APIs & Services > Dashboard
   - Set up budget alerts to avoid unexpected charges

## Additional Resources

- [Google Cloud Vision Documentation](https://cloud.google.com/vision/docs)
- [Python Client Library](https://cloud.google.com/python/docs/reference/vision/latest)
- [Quickstart Guide](https://cloud.google.com/vision/docs/quickstart)

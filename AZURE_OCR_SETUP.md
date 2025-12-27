# Azure OCR Setup Guide

This guide helps you set up Azure Document Intelligence for extracting text from stock chart images.

## Prerequisites

1. Azure account with an active subscription
2. Azure Document Intelligence resource created

## Step 1: Create Azure Document Intelligence Resource

If you haven't already:

1. Go to [Azure Portal](https://portal.azure.com)
2. Click "Create a resource"
3. Search for "Document Intelligence" (or "Form Recognizer")
4. Click "Create" and fill in:
   - **Subscription**: Your Azure subscription
   - **Resource group**: Create new or use existing
   - **Region**: Choose closest to you
   - **Name**: e.g., "stockcharts-ocr"
   - **Pricing tier**: Free (F0) or Standard (S0)
5. Click "Review + Create", then "Create"

## Step 2: Get Your Credentials

1. Go to your Document Intelligence resource in Azure Portal
2. Click on "Keys and Endpoint" in the left sidebar
3. Copy the following:
   - **Endpoint**: e.g., `https://your-resource.cognitiveservices.azure.com/`
   - **Key 1** or **Key 2**: Your API key

## Step 3: Set Environment Variables

Add these to your shell profile (`~/.zshrc` or `~/.bash_profile`):

```bash
# Azure Document Intelligence Credentials
export AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT='https://your-resource.cognitiveservices.azure.com/'
export AZURE_DOCUMENT_INTELLIGENCE_KEY='your-api-key-here'
```

Then reload your shell:
```bash
source ~/.zshrc  # or source ~/.bash_profile
```

### Temporary Setup (for testing)

Or set them temporarily for the current session:
```bash
export AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT='https://your-resource.cognitiveservices.azure.com/'
export AZURE_DOCUMENT_INTELLIGENCE_KEY='your-api-key-here'
```

## Step 4: Install Dependencies

```bash
pip install azure-ai-formrecognizer azure-core
```

Or install all project dependencies:
```bash
pip install -r requirements.txt
```

## Step 5: Test the Setup

Run the extraction script on a test image:

```bash
python3 extract_all_text.py --image "/Users/kailu/Desktop/Projects/ocr/results/20251219_230728/NAAD only.png" -v
```

Expected output:
```
Analyzing: /Users/kailu/Desktop/Projects/ocr/results/20251219_230728/NAAD only.png
  [1] $NAAD Nasdaq - Advance-Decline Issues INDx
  [1] 19-Dec-2025
  [1] $NAAD (Daily) 934.00
  ...

================================================================================
EXTRACTION RESULTS: NAAD only.png
================================================================================

Total lines extracted: 45
Total pages: 1

--------------------------------------------------------------------------------
ALL EXTRACTED TEXT:
--------------------------------------------------------------------------------
  1. $NAAD Nasdaq - Advance-Decline Issues INDx
  2. 19-Dec-2025
  3. $NAAD (Daily) 934.00
  ...
```

## Usage Examples

### Single Image
```bash
# Extract and display in terminal
python3 extract_all_text.py --image "path/to/chart.png" -v

# Save to text file
python3 extract_all_text.py --image "path/to/chart.png" --output results.txt

# Save to JSON with position data
python3 extract_all_text.py --image "path/to/chart.png" --output results.json --format json --show-positions
```

### Batch Processing
```bash
# Process all PNG files in a directory
python3 extract_all_text.py --dir "results/20251219_230728" -v

# Process and save all results to a single file
python3 extract_all_text.py --dir "results/20251219_230728" --output all_results.txt
```

## Troubleshooting

### Error: "Azure credentials not found!"
- Make sure environment variables are set correctly
- Verify with: `echo $AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT`

### Error: "Unauthorized" or "Invalid credentials"
- Check that your API key is correct
- Verify your Azure resource is active and in a supported region

### Error: "Resource not found"
- Ensure your endpoint URL is correct and includes the trailing slash
- Check that the resource hasn't been deleted in Azure Portal

## Pricing

- **Free Tier (F0)**: 500 pages/month free
- **Standard Tier (S0)**: Pay-per-use after free tier

For stock chart images, each image typically counts as 1 page.

See [Azure Document Intelligence Pricing](https://azure.microsoft.com/en-us/pricing/details/form-recognizer/) for details.

## Additional Resources

- [Azure Document Intelligence Documentation](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/)
- Reference implementation: `/Users/kailu/Desktop/Projects/azure-ocr/`

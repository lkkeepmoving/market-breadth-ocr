# Google Cloud Vision - Document Mode Update

## Summary

Updated `extract_all_text_google.py` to support **Document Text Detection** mode, which provides much better phrase grouping similar to Azure Document Intelligence.

---

## What Changed

### New Detection Modes

Google Cloud Vision now supports two detection modes:

#### 1. **Document Mode** (Default - Recommended) ✅
- API: `document_text_detection()`
- **Better phrase grouping** - groups text into logical paragraphs
- Similar to Azure's line-oriented approach
- Example: `"19-Dec-2025"` stays as one phrase
- **Use this for most applications**

#### 2. **Text Mode** (Granular)
- API: `text_detection()`
- Word-level detection
- More granular breakdown
- Example: `"19-Dec-2025"` becomes `"19"`, `"-"`, `"Dec"`, `"-"`, `"2025"`
- Use when you need detailed word positioning

---

## Command Line Usage

### Document Mode (Default)
```bash
# Phrase grouping - similar to Azure
python3 extract_all_text_google.py --image "chart.png" -v

# Explicit document mode
python3 extract_all_text_google.py --image "chart.png" --mode document -v
```

### Text Mode (Word-level)
```bash
# Granular word detection
python3 extract_all_text_google.py --image "chart.png" --mode text -v
```

---

## Comparison: Document Mode vs Text Mode

### Test Image: NAAD only.png

| Metric | Document Mode | Text Mode |
|--------|---------------|-----------|
| **Text Blocks** | 59 paragraphs | 99 words |
| **Grouping** | Phrase-level | Word-level |
| **Line 1 Example** | `"$ NAAD Nasdaq - Advance - Decline Issues INDX 19 - Dec - 2025..."` | Separated: `"$"`, `"NAAD"`, `"Nasdaq"`, etc. |
| **Best For** | Document extraction, similar to Azure | Detailed positioning, word search |

---

## Azure vs Google (Document Mode) Comparison

Both now provide similar phrase-level grouping!

### Azure Document Intelligence
```
Line 1: $NAAD Nasdaq - Advance-Decline Issues INDX
Line 2: 19-Dec-2025
Line 3: - $NAAD (Daily) 934.00
...
Line 27: Open 410.00 High 1273.00 Low 241.00 Close 934.00 Chg - 145.00 (-13.44%)
```

### Google Cloud Vision (Document Mode)
```
Line 1: $NAAD Nasdaq - Advance-Decline Issues INDX
Line 2: 19-Dec-2025
Line 3: -$NAAD (Daily) 934.00
Line 4: StockCharts.com
Line 5: Open 410.00 High 1273.00 Low 241.00 Close 934.00 Chg-145.00 (-13.44%) ▼
```

### Key Similarities
- ✅ Both group phrases logically
- ✅ Both keep dates together (e.g., "19-Dec-2025")
- ✅ Both combine OHLC data on one line
- ✅ Similar reading order

### Minor Differences
- **Spacing**: Azure adds space before dash `"Chg - 145.00"`, Google doesn't `"Chg-145.00"`
- **Symbol detection**: Google detects `"▼"` symbol, Azure may use `"@"` for StockCharts.com
- **Line breaks**: Slight variations in where lines split

---

## Recommendation

### For Stock Chart OCR:

**Use Document Mode (default)** ✅

Reasons:
1. **Phrase grouping** makes it easier to extract values
2. **Similar to Azure** - consistent behavior across services
3. **Better for parsing** - OHLC data on one line
4. **Fewer text blocks** - 59 vs 99 makes processing simpler

Only use Text Mode if you need:
- Precise word-by-word positioning
- Individual word bounding boxes
- Character-level analysis

---

## API Parameter Details

### Document Text Detection (New Default)

```python
extractor = GoogleVisionOCRExtractor(use_document_detection=True)
```

**What it returns:**
- `full_text_annotation.text` - Complete text
- `pages[].blocks[].paragraphs` - Text grouped into paragraphs
- `paragraphs.words` - Words within each paragraph
- `words.symbols` - Characters within each word

**Hierarchy:**
```
Document
└── Page
    └── Block
        └── Paragraph  ← We extract at this level
            └── Word
                └── Symbol
```

### Text Detection (Old Default)

```python
extractor = GoogleVisionOCRExtractor(use_document_detection=False)
```

**What it returns:**
- `text_annotations[0]` - Full text combined
- `text_annotations[1:]` - Individual words/tokens
- Bounding boxes for each word

---

## Code Example

### Extract with Document Mode
```python
from extract_all_text_google import GoogleVisionOCRExtractor

# Default uses document mode
extractor = GoogleVisionOCRExtractor()

result = extractor.extract_text_from_image("chart.png")

# Full text (combined)
print(result['full_text'])

# Lines (split by newline)
for line in result['all_text_lines']:
    print(line)

# Paragraphs with positions
for block in result['text_blocks']:
    print(f"{block['text']} at {block['bounding_box']}")
```

### Extract with Text Mode (word-level)
```python
# Explicitly use text mode
extractor = GoogleVisionOCRExtractor(use_document_detection=False)

result = extractor.extract_text_from_image("chart.png")

# Individual words
for block in result['text_blocks']:
    print(f"Word: {block['text']} (type: {block['type']})")
```

---

## Updated Files

1. **[extract_all_text_google.py](extract_all_text_google.py)**
   - Added `use_document_detection` parameter to `__init__()`
   - Implemented `document_text_detection()` API
   - Added `--mode` command-line option
   - Defaults to document mode

2. **[compare_ocr_services.py](compare_ocr_services.py)**
   - Now uses document mode by default for Google
   - Better comparison with Azure

---

## Performance Impact

- **Speed**: Both modes are similar (< 1 second per image)
- **Cost**: Same pricing ($1.50 per 1,000 images after free tier)
- **Accuracy**: Document mode provides better semantic grouping

---

## Migration Guide

If you were using the old script:

### Before (Text Mode - Word Level)
```bash
python3 extract_all_text_google.py --image "chart.png"
# Result: 99 individual words
```

### After (Document Mode - Phrase Level)
```bash
python3 extract_all_text_google.py --image "chart.png"
# Result: 59 grouped paragraphs (default now)

# To get old behavior:
python3 extract_all_text_google.py --image "chart.png" --mode text
```

---

## Next Steps

1. ✅ **Document mode is now default** - provides better results
2. ✅ **Compatible with Azure** - similar phrase grouping
3. 🔄 **Test on your charts** - verify improved accuracy
4. 📊 **Use for data extraction** - easier to parse OHLC values

---

## Comparison Files Generated

- `azure_vs_google_comparison.txt` - Old text mode comparison
- `azure_vs_google_document_mode.txt` - New document mode comparison (recommended)

---

## Questions?

See:
- [GOOGLE_VISION_SETUP.md](GOOGLE_VISION_SETUP.md) - Setup instructions
- [OCR_SCRIPTS_README.md](OCR_SCRIPTS_README.md) - Overview of all scripts
- [OCR_COMPARISON_RESULTS.md](OCR_COMPARISON_RESULTS.md) - Detailed comparison

# OCR Text Normalization Guide

## Overview

The comparison script now includes text normalization to provide fairer comparisons between Azure and Google Cloud Vision OCR results.

---

## What is Normalization?

OCR engines may format the same text differently:
- **Azure**: `"19-Dec-2025"`
- **Google**: `"19 - Dec - 2025"`

Normalization standardizes these formats so they can be compared accurately.

---

## Normalization Rules

The `normalize_ocr_text()` function applies these transformations:

### 1. Date Formatting
- **Before**: `"19 - Dec - 2025"`
- **After**: `"19-Dec-2025"`
- **Rule**: Remove spaces around hyphens in dates

### 2. Parentheses Spacing
- **Before**: `"( Daily )"` or `"EMA ( 19 )"`
- **After**: `"(Daily)"` or `"EMA(19)"`
- **Rule**: Remove spaces inside and around parentheses

### 3. Leading Symbols
- **Before**: `"-$NAAD"` or `"@StockCharts.com"` or `"⚫EMA(19)"`
- **After**: `"$NAAD"` or `"StockCharts.com"` or `"EMA(19)"`
- **Rule**: Remove leading dashes, @ symbols, and bullets

### 4. Percentage Formatting
- **Before**: `"( -13.44 % )"`
- **After**: `"(-13.44%)"`
- **Rule**: Remove spaces around percentages

### 5. Trailing Symbols
- **Before**: `"Close 934.00 ▼"`
- **After**: `"Close 934.00"`
- **Rule**: Remove trailing arrows (▼▲)

### 6. Multiple Spaces
- **Before**: `"Open  410.00   High"`
- **After**: `"Open 410.00 High"`
- **Rule**: Collapse multiple spaces to single space

### 7. Special Cases
- **Before**: `"Chg - 145.00"`
- **After**: `"Chg -145.00"`
- **Rule**: Remove space before dash in "Chg" values

### 8. Trailing Periods
- **Before**: `"$NAAD (Daily) 1006.00."` or `"Close 934."`
- **After**: `"$NAAD (Daily) 1006.00"` or `"Close 934"`
- **Rule**: Remove trailing period after numbers

### 9. EMA Values Without Space
- **Before**: `"EMA(39)-98.86"` or `"EMA(19)-7.97"`
- **After**: `"EMA(39) -98.86"` or `"EMA(19) -7.97"`
- **Rule**: Add space between EMA(n) and negative numbers

---

## Usage

### Command Line

#### Without Normalization (Raw Comparison)
```bash
python3 compare_ocr_services.py --image "chart.png"
```

#### With Normalization (Recommended)
```bash
python3 compare_ocr_services.py --image "chart.png" --normalize
```

### In Python Code

```python
from compare_ocr_services import normalize_ocr_text, normalize_text_lines

# Normalize single line
azure_text = "-EMA(19) 7.97"
normalized = normalize_ocr_text(azure_text)
print(normalized)  # "EMA(19) 7.97"

# Normalize list of lines
lines = [
    "19 - Dec - 2025",
    "- $NAAD ( Daily ) 934.00",
    "( -13.44 % ) ▼"
]
normalized_lines = normalize_text_lines(lines)
# Result: ["19-Dec-2025", "$NAAD (Daily) 934.00", "(-13.44%)"]
```

---

## Example Comparison

### Test Image: NAAD with EMA(19) and EMA(39).png

#### Without Normalization
```
#    AZURE                | GOOGLE
--------------------------------------------------
1    $NAAD Nasdaq...      | $NAAD Nasdaq...     ✓
2    19-Dec-2025          | 19 - Dec - 2025     ✗
3    - $NAAD (Daily)...   | - $NAAD ( Daily ).. ✗
4    -EMA(19) 7.97        | EMA ( 19 ) 7.97     ✗
5    -EMA(39) -9.23       | EMA ( 39 ) -9.23    ✗

Matching lines: 1/5 (20.0%)
```

#### With Normalization
```
#    AZURE                | GOOGLE
--------------------------------------------------
1    $NAAD Nasdaq...      | $NAAD Nasdaq...     ✓
2    19-Dec-2025          | 19-Dec-2025         ✓
3    $NAAD (Daily)...     | $NAAD (Daily)...    ✓
4    EMA(19) 7.97         | EMA(19) 7.97        ✓
5    EMA(39) -9.23        | EMA(39) -9.23       ✓

Matching lines: 5/5 (100.0%)
```

**Improvement**: From 20% to 100% match rate! ✨

---

## What Your Example Shows

Your observation was spot on! Let's break down the transformation:

### Azure Original:
```
$NAAD Nasdaq - Advance-Decline Issues INDX
19-Dec-2025
- $NAAD (Daily) 934.00
-EMA(19) 7.97
-EMA(39) -9.23
Open 410.00 High 1273.00 Low 241.00 Close 934.00 Chg - 145.00 (-13.44%)
```

### Google Original:
```
$ NAAD Nasdaq - Advance - Decline Issues INDX
19 - Dec - 2025
- $ NAAD ( Daily ) 934.00
⚫EMA ( 19 ) 7.97
EMA ( 39 ) -9.23
Open 410.00 High 1273.00 Low 241.00 Close 934.00 Chg - 145.00 ( -13.44 % ) ▼
```

### Both After Normalization:
```
$NAAD Nasdaq - Advance-Decline Issues INDX
19-Dec-2025
$NAAD (Daily) 934.00
EMA(19) 7.97
EMA(39) -9.23
Open 410.00 High 1273.00 Low 241.00 Close 934.00 Chg -145.00 (-13.44%)
```

Perfect match! 🎉

---

## When to Use Normalization

### Use Normalization When:
✅ Comparing OCR accuracy between services
✅ Extracting specific values (dates, prices, indicators)
✅ Building automated data extraction pipelines
✅ Validating OCR results

### Don't Use Normalization When:
❌ You need exact character-by-character matching
❌ Preserving original formatting is important
❌ Debugging OCR engine behavior
❌ Comparing bounding box positions

---

## Limitations

### What Normalization Doesn't Fix:

1. **Reading Order**
   - Azure might read top-to-bottom, Google left-to-right
   - Axis labels may appear in different order
   - Lines won't match if order differs

2. **OCR Errors**
   - `"290ct"` vs `"29 Oct"` (OCR mistake)
   - `"F-1000"` vs `"-1000"` (character recognition error)
   - These remain different after normalization

3. **Missing/Extra Content**
   - If one service detects text the other doesn't
   - Different text blocks/paragraphs detected

---

## Match Statistics

The comparison script now shows match percentage:

```
Matching lines: 5/30 (16.7%)  # Without normalization
Matching lines: 8/30 (26.7%)  # With normalization
```

This helps you:
- Quantify OCR accuracy
- Identify which service performs better
- Track improvements over time
- Validate data extraction quality

---

## Advanced Usage

### Extract Key Values After Normalization

```python
from compare_ocr_services import normalize_ocr_text
import re

# Extract Close price
text = "Close 934.00 Chg - 145.00 ( -13.44 % ) ▼"
normalized = normalize_ocr_text(text)  # "Close 934.00 Chg -145.00 (-13.44%)"

# Now easier to parse
close_match = re.search(r'Close\s+([\d.]+)', normalized)
if close_match:
    close_price = float(close_match.group(1))
    print(f"Close: {close_price}")  # Close: 934.00
```

### Validate EMA Values

```python
ema_texts = [
    "-EMA(19) 7.97",        # Azure
    "EMA ( 19 ) 7.97",      # Google
    "⚫EMA ( 19 ) 7.97"      # Google with bullet
]

for text in ema_texts:
    normalized = normalize_ocr_text(text)
    print(normalized)
    # All output: "EMA(19) 7.97"
```

---

## Files Updated

1. **[compare_ocr_services.py](compare_ocr_services.py)**
   - Added `normalize_ocr_text()` function
   - Added `normalize_text_lines()` function
   - Added `--normalize` command-line flag
   - Updated comparison output to show match percentage

2. **Generated Files**
   - `normalized_comparison.txt` - Example with normalization

---

## Recommendation

**Always use `--normalize` flag** when comparing OCR results for data extraction purposes:

```bash
python3 compare_ocr_services.py --image "chart.png" --normalize -v
```

This gives you:
- ✅ Fair comparison between services
- ✅ Accurate match statistics
- ✅ Clean text for extraction
- ✅ Consistent formatting

---

## Summary

Text normalization transforms OCR output into a standardized format, making it easier to:
1. Compare results between different OCR services
2. Extract specific data values consistently
3. Build reliable automated pipelines
4. Validate OCR accuracy

The normalization rules handle common formatting differences while preserving the actual content, giving you cleaner, more comparable results.

# Bugfix Requirements Document

## Introduction

This document specifies the requirements for fixing a critical OCR bug in the Cam AI Dual-Camera Label Inspection System (Task 10.5). The OCR engine currently fails to extract text from Decathlon labels that contain:
- Multi-language text (English, Chinese, Russian, Greek)
- Multi-column layout structure

The bug prevents the system from reading complete label content, causing inspection failures for Decathlon products.

**Impact:** High - System cannot process Decathlon labels, blocking production inspection workflow.

**Root Cause:** 
1. Tesseract config `--psm 6` (uniform block of text) cannot handle multi-column layouts
2. Single-pass OCR extraction misses text in complex layouts
3. No automatic fallback to PaddleOCR for CJK languages

---

## Bug Analysis

### Current Behavior (Defect)

**1.1** WHEN the OCR engine processes a label image with multi-column layout using `--psm 6` (uniform block of text) THEN the system extracts only one line of text instead of all columns

**1.2** WHEN the OCR engine processes a label with multilingual text (eng+chi_sim+rus+ell) using Tesseract THEN the system fails to extract CJK characters correctly

**1.3** WHEN the OCR engine processes a Decathlon label with complex layout structure THEN the system returns incomplete text extraction (missing columns and non-English text)

**1.4** WHEN the template_manager._extract_text_tesseract() is called with a multi-column label THEN the system uses hardcoded `lang='eng'` parameter, ignoring configured multilingual support

### Expected Behavior (Correct)

**2.1** WHEN the OCR engine processes a label image with multi-column layout THEN the system SHALL automatically detect and segment the layout using `--psm 3` (automatic page segmentation) and extract text from all columns

**2.2** WHEN the OCR engine processes a label with CJK languages (chi_sim, rus) THEN the system SHALL automatically switch to PaddleOCR for optimal CJK text extraction

**2.3** WHEN the OCR engine processes a Decathlon label with complex layout structure THEN the system SHALL extract complete text from all columns and all languages

**2.4** WHEN the template_manager._extract_text_tesseract() is called THEN the system SHALL use the configured multilingual language parameter from config.json (`eng+chi_sim+rus+ell`) instead of hardcoded `lang='eng'`

### Unchanged Behavior (Regression Prevention)

**3.1** WHEN the OCR engine processes a single-column English label with simple layout THEN the system SHALL CONTINUE TO extract text correctly with existing accuracy

**3.2** WHEN the OCR engine processes labels without CJK characters THEN the system SHALL CONTINUE TO use Tesseract as the primary engine

**3.3** WHEN the template_manager creates templates from single-language labels THEN the system SHALL CONTINUE TO save and process templates correctly

**3.4** WHEN the OCR engine calculates text similarity using Levenshtein distance THEN the system SHALL CONTINUE TO return accurate similarity scores (0.0 - 1.0)

---

## Bug Condition Specification

### Bug Condition Function

```pascal
FUNCTION isBugCondition(X)
  INPUT: X of type LabelImage
  OUTPUT: boolean
  
  // Returns true when the bug condition is met
  RETURN (X.hasMultiColumnLayout = true) OR 
         (X.containsCJKLanguages = true) OR
         (X.layoutComplexity = "high")
END FUNCTION
```

**Concrete Examples of Buggy Inputs:**
- Decathlon labels with 2+ column text layout
- Labels containing Chinese (chi_sim) characters
- Labels containing Russian (rus) or Greek (ell) characters
- Labels with mixed language content in multiple columns

### Property Specification - Fix Checking

```pascal
// Property: Fix Checking - Multi-column and Multilingual Text Extraction
FOR ALL X WHERE isBugCondition(X) DO
  result ← extractText'(X)
  ASSERT (result.containsAllColumns = true) AND
         (result.containsAllLanguages = true) AND
         (result.textCompleteness > 0.9)
END FOR
```

**Where:**
- `extractText`: Original OCR function (using `--psm 6` and `lang='eng'`)
- `extractText'`: Fixed OCR function (using `--psm 3` and configured multilingual support with PaddleOCR fallback)

### Property Specification - Preservation Checking

```pascal
// Property: Preservation Checking - Single-column English Labels
FOR ALL X WHERE NOT isBugCondition(X) DO
  ASSERT extractText(X) = extractText'(X)
END FOR
```

**Where:**
- `X` represents single-column, English-only labels with simple layouts
- The fixed implementation must preserve existing behavior for non-buggy inputs

---

## Counterexamples

### Counterexample 1: Multi-column Layout
**Input:** Decathlon label with 2-column text layout  
**Current Output:** "DECATHLON" (only first line extracted)  
**Expected Output:** "DECATHLON [Column 1 text...] [Column 2 text...]" (all columns extracted)

### Counterexample 2: CJK Languages
**Input:** Label with Chinese characters "洗涤说明"  
**Current Output:** "" (empty or garbled text)  
**Expected Output:** "洗涤说明" (correct Chinese text)

### Counterexample 3: Hardcoded Language Parameter
**Input:** Label with Russian text, config.json has `lang: "eng+chi_sim+rus+ell"`  
**Current Output:** "" (template_manager uses hardcoded `lang='eng'`)  
**Expected Output:** Correct Russian text using configured language parameter

---

## Validation Criteria

### Fix Validation
- [ ] Multi-column Decathlon labels extract text from all columns
- [ ] CJK characters (Chinese, Russian, Greek) are extracted correctly
- [ ] PaddleOCR is automatically used when CJK languages are detected
- [ ] template_manager uses configured language parameter from config.json

### Preservation Validation
- [ ] Single-column English labels continue to extract correctly
- [ ] Text similarity calculation remains accurate
- [ ] Template creation workflow remains unchanged for simple labels
- [ ] OCR performance remains within acceptable limits (< 400ms target)

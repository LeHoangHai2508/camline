# Bugfix Requirements Document

## Introduction

This document specifies the requirements for fixing a critical OCR regression bug in the Cam AI Dual-Camera Label Inspection System. After upgrading the OCR configuration from `--psm 6 lang=eng` to `--psm 3 lang=eng+chi_sim+rus+ell`, the OCR engine now returns garbage characters instead of correct text.

**Impact:** Critical - OCR is completely non-functional, returning meaningless character sequences that block all inspection workflows.

**Context:** This bug appeared AFTER implementing the multilingual multi-column fix. The previous configuration (`--psm 6 lang=eng`) worked correctly for single-language labels, but the upgraded configuration produces garbage output.

**Root Cause Hypothesis:**
1. Missing Tesseract language data files (`.traineddata`) for `chi_sim`, `rus`, or `ell`
2. Incorrect PSM mode interaction with multilingual configuration
3. Image preprocessing issues causing unreadable input to Tesseract
4. Coordinate/cropping errors producing blank or corrupted image regions

---

## Bug Analysis

### Current Behavior (Defect)

**1.1** WHEN the OCR engine processes a label image with configuration `--psm 3 lang=eng+chi_sim+rus+ell` THEN the system returns garbage characters like "D> sei cons BYES! BABAR ee @pecar HLON" (38 characters) instead of readable text

**1.2** WHEN the OCR engine processes a label image with configuration `--psm 3 lang=eng+chi_sim+rus+ell` THEN the system returns garbage characters like "3% Battin ROG A THATS 1% aay "i es a + + BRA" (44 characters) instead of readable text

**1.3** WHEN Tesseract is missing required language data files (`.traineddata`) for configured languages (`chi_sim`, `rus`, `ell`) THEN the system does not detect the error and continues to return garbage output instead of falling back to `lang='eng'`

**1.4** WHEN the OCR engine encounters errors during text extraction THEN the system does not log sufficient diagnostic information (Tesseract command, image quality, error details) to debug the issue

**1.5** WHEN the image cropping produces blank, corrupted, or low-quality ROI regions THEN the system does not save intermediate images for debugging and continues processing with garbage output

### Expected Behavior (Correct)

**2.1** WHEN the OCR engine processes a label image with configuration `--psm 3 lang=eng+chi_sim+rus+ell` AND all required language data files are present THEN the system SHALL return correct readable text from the label

**2.2** WHEN Tesseract is missing required language data files for configured languages THEN the system SHALL detect the error, log a warning, and automatically fall back to `lang='eng'` to ensure basic functionality

**2.3** WHEN the OCR engine encounters errors during text extraction THEN the system SHALL log detailed diagnostic information including:
   - The exact Tesseract command being executed
   - Image dimensions and quality metrics
   - Error messages from Tesseract
   - Confidence scores for extracted text

**2.4** WHEN the image cropping produces ROI regions THEN the system SHALL optionally save intermediate cropped images to a `temp/` directory for debugging purposes

**2.5** WHEN the OCR engine detects low-quality or blank images THEN the system SHALL return an empty string with a clear error message instead of garbage characters

**2.6** WHEN the OCR configuration includes PSM mode 3 THEN the system SHALL verify that PSM 3 is appropriate for the label layout, and provide an option to test with PSM 6 for comparison

### Unchanged Behavior (Regression Prevention)

**3.1** WHEN the OCR engine processes labels with the original configuration `--psm 6 lang=eng` THEN the system SHALL CONTINUE TO extract text correctly as it did before the upgrade

**3.2** WHEN the OCR engine processes single-column English labels THEN the system SHALL CONTINUE TO return accurate text extraction regardless of PSM mode

**3.3** WHEN the OCR engine calculates text similarity using Levenshtein distance THEN the system SHALL CONTINUE TO return accurate similarity scores (0.0 - 1.0)

**3.4** WHEN the template creation workflow processes valid label images THEN the system SHALL CONTINUE TO create templates successfully without errors

---

## Bug Condition Specification

### Bug Condition Function

```pascal
FUNCTION isBugCondition(X)
  INPUT: X of type OCRInput
  OUTPUT: boolean
  
  // Returns true when the bug condition is met
  RETURN (X.config.lang CONTAINS 'chi_sim' OR 
          X.config.lang CONTAINS 'rus' OR 
          X.config.lang CONTAINS 'ell') AND
         (X.missingLanguageDataFiles = true OR
          X.imageQuality = 'corrupted' OR
          X.imageQuality = 'blank')
END FUNCTION
```

**Concrete Examples of Buggy Inputs:**
- OCR configuration with `lang='eng+chi_sim+rus+ell'` but missing `.traineddata` files
- Cropped ROI images that are blank or corrupted due to coordinate errors
- Images with very low quality or resolution that produce unreadable text
- PSM 3 mode applied to labels where PSM 6 would be more appropriate

### Property Specification - Fix Checking

```pascal
// Property: Fix Checking - Garbage Output Prevention
FOR ALL X WHERE isBugCondition(X) DO
  result ← extractText'(X)
  ASSERT (result.isGarbage = false) AND
         (result.text = "" OR result.isReadableText = true) AND
         (result.errorHandling = "graceful")
END FOR
```

**Where:**
- `extractText`: Original OCR function (no error handling, returns garbage)
- `extractText'`: Fixed OCR function (with language pack validation, fallback, and error handling)
- `isGarbage`: Function that detects nonsensical character sequences
- `isReadableText`: Function that validates text contains meaningful words
- `errorHandling`: Ensures errors are logged and fallback mechanisms are triggered

### Property Specification - Preservation Checking

```pascal
// Property: Preservation Checking - Valid OCR Inputs
FOR ALL X WHERE NOT isBugCondition(X) DO
  ASSERT extractText(X) = extractText'(X)
END FOR
```

**Where:**
- `X` represents valid OCR inputs with correct configuration and good image quality
- The fixed implementation must preserve existing behavior for non-buggy inputs

---

## Counterexamples

### Counterexample 1: Missing Language Data Files
**Input:** Label image with English text, OCR config `lang='eng+chi_sim+rus+ell'`, but `chi_sim.traineddata` is missing  
**Current Output:** "D> sei cons BYES! BABAR ee @pecar HLON" (garbage characters)  
**Expected Output:** Correct English text (with fallback to `lang='eng'` and warning logged)

### Counterexample 2: Corrupted Image Crop
**Input:** Label image with incorrect ROI coordinates producing blank/corrupted crop  
**Current Output:** "3% Battin ROG A THATS 1% aay "i es a + + BRA" (garbage characters)  
**Expected Output:** Empty string with error message "Invalid or blank image region"

### Counterexample 3: PSM Mode Mismatch
**Input:** Simple single-column label processed with PSM 3 (automatic page segmentation)  
**Current Output:** Garbage characters due to over-segmentation  
**Expected Output:** Correct text (with option to test PSM 6 for comparison)

### Counterexample 4: No Diagnostic Logging
**Input:** Any label producing garbage output  
**Current Output:** Garbage text with no diagnostic information  
**Expected Output:** Garbage text with detailed logs (Tesseract command, image info, error details)

---

## Validation Criteria

### Fix Validation
- [ ] OCR with multilingual config returns correct text when all language data files are present
- [ ] OCR automatically falls back to `lang='eng'` when language data files are missing
- [ ] OCR logs detailed diagnostic information for all extraction attempts
- [ ] OCR saves intermediate cropped images to `temp/` directory for debugging
- [ ] OCR returns empty string with clear error for blank/corrupted images instead of garbage
- [ ] OCR provides option to test PSM 6 vs PSM 3 for layout comparison

### Preservation Validation
- [ ] OCR with original config `--psm 6 lang=eng` continues to work correctly
- [ ] Single-column English labels extract correctly regardless of PSM mode
- [ ] Text similarity calculation remains accurate
- [ ] Template creation workflow remains unchanged for valid inputs

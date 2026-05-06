# OCR Garbage Output After Config Upgrade - Bugfix Design

## Overview

This design addresses a critical OCR regression where upgrading from `--psm 6 lang=eng` to `--psm 3 lang=eng+chi_sim+rus+ell` causes the system to return garbage characters instead of correct text. The fix implements **defensive logic** to detect and handle missing language packs, image quality issues, and PSM mode mismatches.

The core strategy is **fail-safe with fallback**: validate language packs before use, save debug images for troubleshooting, compare PSM modes dynamically, and gracefully degrade to `lang='eng'` when multilingual extraction fails.

**Key Defensive Mechanisms:**
1. **Language Pack Validation**: Detect missing `.traineddata` files and auto-fallback to `lang='eng'`
2. **Image Debug Mechanism**: Save preprocessed images to `temp/debug_ocr/` for troubleshooting
3. **Dynamic PSM Comparison**: Test both PSM 3 and PSM 6, select result with higher confidence
4. **Graceful Fallback**: Return English-only results when multilingual extraction produces garbage

## Glossary

- **Bug_Condition (C)**: The condition that triggers garbage output - missing language packs OR corrupted images OR PSM mode mismatch
- **Property (P)**: The desired behavior - return readable text or empty string with error, never garbage
- **Preservation**: Existing OCR behavior for valid inputs (good images, correct config) must remain unchanged
- **Language Pack**: Tesseract `.traineddata` files required for each language (e.g., `chi_sim.traineddata`, `rus.traineddata`)
- **PSM (Page Segmentation Mode)**: Tesseract configuration controlling layout detection
  - `--psm 3`: Automatic page segmentation (for multi-column)
  - `--psm 6`: Uniform block of text (for single-column)
- **Garbage Detection**: Logic to identify nonsensical character sequences (e.g., "D> sei cons BYES! BABAR")
- **CLAHE**: Contrast Limited Adaptive Histogram Equalization - image preprocessing technique
- **Confidence Score**: Tesseract's confidence rating (0-100) for extracted text quality

## Bug Details

### Bug Condition

The bug manifests when the OCR engine processes labels with multilingual configuration but encounters missing language packs, corrupted images, or PSM mode mismatches. The system returns garbage characters instead of detecting the error and falling back gracefully.

**Formal Specification:**
```
FUNCTION isBugCondition(input)
  INPUT: input of type OCRInput
  OUTPUT: boolean
  
  RETURN (input.config.lang CONTAINS 'chi_sim' OR 
          input.config.lang CONTAINS 'rus' OR 
          input.config.lang CONTAINS 'ell') AND
         (input.missingLanguageDataFiles = true OR
          input.imageQuality = 'corrupted' OR
          input.imageQuality = 'blank' OR
          input.psmModeMismatch = true)
END FUNCTION
```

### Examples

- **Missing language pack**: Config has `lang='eng+chi_sim+rus+ell'` but `chi_sim.traineddata` is missing → Tesseract returns "D> sei cons BYES! BABAR" (garbage)
- **Corrupted image crop**: ROI coordinates produce blank/corrupted region → Tesseract returns "3% Battin ROG A THATS 1% aay" (garbage)
- **PSM mode mismatch**: Simple single-column label processed with PSM 3 → Over-segmentation produces garbage
- **Low-quality image**: Blurry or noisy image after preprocessing → Tesseract returns nonsensical characters
- **Edge case - All languages missing**: Config has `lang='chi_sim+rus+ell'` but all `.traineddata` files missing → Complete OCR failure

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- OCR with original config `--psm 6 lang=eng` must continue to work correctly
- Single-column English labels must extract correctly regardless of PSM mode
- Text similarity calculation (Levenshtein distance) must remain unchanged
- Template creation workflow must remain unchanged for valid inputs
- OCR performance must remain within acceptable limits (< 400ms target)

**Scope:**
All inputs that do NOT involve missing language packs, corrupted images, or PSM mismatches should be completely unaffected by this fix. This includes:
- Valid label images with correct configuration
- Single-language English labels
- Labels with all required language packs installed
- High-quality preprocessed images

## Hypothesized Root Cause

Based on the bug description, code analysis, and test results, the root causes are:

1. **Missing Language Pack Detection**: The system does not validate that required `.traineddata` files exist before using them
   - Tesseract fails silently when language packs are missing
   - Returns garbage characters instead of raising an error
   - Solution: Run `tesseract --list-langs` to detect available languages, filter config to only use installed packs

2. **No Image Quality Validation**: The system does not check if preprocessed images are readable before OCR
   - Blank or corrupted ROI regions produce garbage output
   - No intermediate image saving for debugging
   - Solution: Save preprocessed images to `temp/debug_ocr/`, validate image is not blank

3. **No PSM Mode Comparison**: The system uses PSM 3 for all labels without testing if PSM 6 would be better
   - PSM 3 may over-segment simple single-column labels
   - No confidence score comparison between modes
   - Solution: Test both PSM 3 and PSM 6, select result with higher confidence

4. **No Fallback Mechanism**: The system does not fall back to `lang='eng'` when multilingual extraction fails
   - Garbage output is returned directly to user
   - No error detection or recovery
   - Solution: Detect garbage output, retry with `lang='eng'` as fallback

5. **Insufficient Diagnostic Logging**: The system does not log enough information to debug OCR failures
   - No Tesseract command logging
   - No image quality metrics
   - No confidence scores
   - Solution: Add detailed logging for all OCR attempts

## Correctness Properties

Property 1: Bug Condition - Garbage Output Prevention

_For any_ OCR input where the bug condition holds (missing language packs OR corrupted images OR PSM mismatch), the fixed OCR function SHALL detect the error, log diagnostic information, and return either correct text (via fallback) or an empty string with clear error message, but NEVER garbage characters.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6**

Property 2: Preservation - Valid OCR Input Behavior

_For any_ OCR input where the bug condition does NOT hold (valid images, correct config, all language packs present), the fixed OCR function SHALL produce the same result as the original function, preserving existing accuracy and performance.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4**

## Fix Implementation

### Changes Required

Assuming our root cause analysis is correct:

**File**: `src/processing_layer/simple_ocr.py`

**Class**: `TesseractOCR`

**Specific Changes**:

1. **Add Language Pack Validation Method**: Detect available Tesseract languages and filter config
   ```python
   def _get_available_languages(self) -> List[str]:
       """
       Get list of available Tesseract languages by running tesseract --list-langs
       
       Returns:
           List of available language codes (e.g., ['eng', 'chi_sim', 'rus'])
       """
       try:
           result = subprocess.run(
               ['tesseract', '--list-langs'],
               capture_output=True,
               text=True,
               timeout=5
           )
           # Parse output to extract language codes
           lines = result.stdout.split('\n')
           languages = []
           for line in lines:
               line = line.strip()
               # Skip header lines and empty lines
               if line and not line.startswith('List of') and not line.startswith('('):
                   # Handle both simple names and script/ prefixed names
                   if not line.startswith('script/'):
                       languages.append(line)
           return languages
       except Exception as e:
           logger.warning(f"Failed to detect available languages: {e}")
           return ['eng']  # Fallback to English only
   
   def _validate_and_filter_languages(self, lang: str) -> str:
       """
       Validate requested languages against available language packs
       Filter out missing languages and return valid subset
       
       Args:
           lang: Requested language string (e.g., 'eng+chi_sim+rus+ell')
       
       Returns:
           Filtered language string with only available languages
       """
       available = self._get_available_languages()
       requested = lang.split('+')
       
       valid_langs = []
       missing_langs = []
       
       for req_lang in requested:
           req_lang = req_lang.strip()
           if req_lang in available:
               valid_langs.append(req_lang)
           else:
               missing_langs.append(req_lang)
       
       if missing_langs:
           logger.warning(
               f"Missing Tesseract language packs: {missing_langs}. "
               f"Install with: tesseract-ocr-{missing_langs[0]} (or download .traineddata files)"
           )
       
       if not valid_langs:
           logger.error("No valid languages found, falling back to 'eng'")
           return 'eng'
       
       filtered = '+'.join(valid_langs)
       if filtered != lang:
           logger.info(f"Filtered languages from '{lang}' to '{filtered}'")
       
       return filtered
   ```

2. **Add Image Debug Saving Method**: Save preprocessed images for troubleshooting
   ```python
   def _save_debug_image(self, image: np.ndarray, stage: str, roi: Optional[ROI] = None):
       """
       Save intermediate image for debugging
       
       Args:
           image: Image to save
           stage: Processing stage name (e.g., 'grayscale', 'clahe', 'binary')
           roi: ROI information (optional)
       """
       try:
           import os
           from datetime import datetime
           
           # Create debug directory
           debug_dir = Path('temp/debug_ocr')
           debug_dir.mkdir(parents=True, exist_ok=True)
           
           # Generate filename with timestamp
           timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
           roi_info = f"_roi_{roi.x}_{roi.y}_{roi.width}_{roi.height}" if roi else ""
           filename = f"ocr_debug_{timestamp}_{stage}{roi_info}.png"
           filepath = debug_dir / filename
           
           # Save image
           cv2.imwrite(str(filepath), image)
           logger.debug(f"Saved debug image: {filepath}")
           
       except Exception as e:
           logger.warning(f"Failed to save debug image: {e}")
   ```

3. **Add Garbage Detection Method**: Identify nonsensical character sequences
   ```python
   def _is_garbage_text(self, text: str, min_confidence: float = 0.0) -> bool:
       """
       Detect if extracted text is garbage (nonsensical characters)
       
       Args:
           text: Extracted text
           min_confidence: Minimum average confidence score (0-1)
       
       Returns:
           True if text appears to be garbage
       """
       if not text or len(text.strip()) == 0:
           return False  # Empty is not garbage, it's just empty
       
       # Check for excessive special characters
       special_chars = sum(1 for c in text if not c.isalnum() and not c.isspace())
       special_ratio = special_chars / len(text)
       if special_ratio > 0.5:  # More than 50% special characters
           logger.warning(f"High special character ratio: {special_ratio:.2f}")
           return True
       
       # Check for excessive uppercase/lowercase mixing in short sequences
       # Garbage often has random case: "BYes! BABAR ee @pecar"
       words = text.split()
       mixed_case_words = 0
       for word in words:
           if len(word) > 2:
               has_upper = any(c.isupper() for c in word)
               has_lower = any(c.islower() for c in word)
               if has_upper and has_lower:
                   mixed_case_words += 1
       
       if len(words) > 0 and mixed_case_words / len(words) > 0.7:
           logger.warning(f"High mixed-case ratio: {mixed_case_words}/{len(words)}")
           return True
       
       # Check average confidence score if available
       if min_confidence > 0 and min_confidence < 0.3:
           logger.warning(f"Low confidence score: {min_confidence:.2f}")
           return True
       
       return False
   ```

4. **Add Dynamic PSM Comparison Method**: Test both PSM 3 and PSM 6, select best result
   ```python
   def _extract_with_psm_comparison(
       self, 
       image: np.ndarray, 
       lang: str
   ) -> Tuple[str, float, str]:
       """
       Extract text with both PSM 3 and PSM 6, return result with higher confidence
       
       Args:
           image: Preprocessed image
           lang: Language configuration
       
       Returns:
           Tuple of (text, confidence, psm_mode_used)
       """
       results = []
       
       for psm_mode in ['3', '6']:
           try:
               config = f'--psm {psm_mode} --oem 3'
               data = pytesseract.image_to_data(
                   image,
                   lang=lang,
                   config=config,
                   output_type=pytesseract.Output.DICT
               )
               
               # Calculate average confidence
               confidences = [float(c) for c in data['conf'] if c != '-1']
               avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
               
               # Extract text
               text_parts = [data['text'][i].strip() for i in range(len(data['text'])) 
                           if data['text'][i].strip() and float(data['conf'][i]) > 0]
               text = ' '.join(text_parts)
               
               results.append((text, avg_confidence, psm_mode))
               logger.debug(f"PSM {psm_mode}: confidence={avg_confidence:.2f}, text='{text[:50]}...'")
               
           except Exception as e:
               logger.warning(f"PSM {psm_mode} extraction failed: {e}")
               results.append(("", 0.0, psm_mode))
       
       # Select result with higher confidence
       best_result = max(results, key=lambda x: x[1])
       logger.info(f"Selected PSM {best_result[2]} (confidence: {best_result[1]:.2f})")
       
       return best_result
   ```

5. **Update `extract_text` Method**: Integrate all defensive mechanisms
   ```python
   def extract_text(self, image: np.ndarray, roi: Optional[ROI] = None) -> OCRResult:
       """
       Extract text using Tesseract with defensive error handling
       
       Args:
           image: Input image (preprocessed)
           roi: Region of Interest (optional)
           
       Returns:
           OCRResult with extracted text
       """
       start_time = time.time()
       
       try:
           # Extract ROI if specified
           if roi is not None:
               image = roi.extract_from_image(image)
           
           # Validate image
           if image is None or image.size == 0:
               return OCRResult(
                   full_text="",
                   success=False,
                   error_message="Empty or invalid image",
                   processing_time=time.time() - start_time
               )
           
           # Check if image is blank (all white or all black)
           mean_intensity = np.mean(image)
           if mean_intensity < 10 or mean_intensity > 245:
               logger.warning(f"Image appears blank (mean intensity: {mean_intensity:.1f})")
               return OCRResult(
                   full_text="",
                   success=False,
                   error_message=f"Blank or low-quality image (intensity: {mean_intensity:.1f})",
                   processing_time=time.time() - start_time
               )
           
           # Preprocess for OCR
           processed = self._preprocess_for_ocr(image)
           
           # Save debug image
           self._save_debug_image(processed, 'preprocessed', roi)
           
           # Validate and filter languages
           validated_lang = self._validate_and_filter_languages(self.lang)
           
           # Log Tesseract command for debugging
           logger.info(f"Tesseract command: lang={validated_lang}, config={self.config}")
           
           # Try extraction with validated languages
           text, avg_confidence, psm_used = self._extract_with_psm_comparison(
               processed, 
               validated_lang
           )
           
           # Check if result is garbage
           if self._is_garbage_text(text, avg_confidence / 100.0):
               logger.warning(f"Garbage output detected: '{text}' (confidence: {avg_confidence:.2f})")
               
               # Fallback to English-only
               if validated_lang != 'eng':
                   logger.info("Falling back to lang='eng'")
                   text_fallback, conf_fallback, psm_fallback = self._extract_with_psm_comparison(
                       processed,
                       'eng'
                   )
                   
                   if not self._is_garbage_text(text_fallback, conf_fallback / 100.0):
                       logger.info(f"Fallback successful: '{text_fallback}' (confidence: {conf_fallback:.2f})")
                       text = text_fallback
                       avg_confidence = conf_fallback
                       psm_used = psm_fallback
                   else:
                       logger.error("Fallback also produced garbage, returning empty string")
                       return OCRResult(
                           full_text="",
                           success=False,
                           error_message="OCR produced garbage output even with fallback",
                           processing_time=time.time() - start_time
                       )
           
           # Parse detailed results for regions
           data = pytesseract.image_to_data(
               processed,
               lang=validated_lang,
               config=f'--psm {psm_used} --oem 3',
               output_type=pytesseract.Output.DICT
           )
           
           regions = []
           n_boxes = len(data['text'])
           for i in range(n_boxes):
               text_part = data['text'][i].strip()
               conf = float(data['conf'][i])
               
               if text_part and conf > 0:
                   x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
                   regions.append(TextRegion(
                       text=text_part,
                       confidence=conf / 100.0,
                       bbox=(x, y, w, h)
                   ))
           
           processing_time = time.time() - start_time
           
           logger.info(
               f"Tesseract extracted: '{text}' "
               f"(confidence: {avg_confidence:.2f}, time: {processing_time:.3f}s, psm: {psm_used})"
           )
           
           return OCRResult(
               full_text=text,
               regions=regions,
               processing_time=processing_time,
               success=True
           )
           
       except Exception as e:
           processing_time = time.time() - start_time
           logger.error(f"Tesseract OCR failed: {e}")
           import traceback
           logger.error(traceback.format_exc())
           return OCRResult(
               full_text="",
               success=False,
               error_message=str(e),
               processing_time=processing_time
           )
   ```

6. **Update `__init__` Method**: Validate languages on initialization
   ```python
   def __init__(self, lang: str = 'eng', config: str = '--psm 3 --oem 3'):
       """
       Initialize Tesseract OCR with language pack validation
       
       Args:
           lang: Language code (default 'eng')
           config: Tesseract configuration string
       """
       # Validate and filter languages
       self.lang = self._validate_and_filter_languages(lang)
       self.config = config
       logger.info(f"TesseractOCR initialized (lang={self.lang}, config={config})")
   ```

### Architecture Changes

**Component Interaction:**
```
OCR Input (image + config)
         ↓
    TesseractOCR.__init__
         ↓
    _validate_and_filter_languages() → _get_available_languages()
         ↓ (filters to valid languages)
    extract_text()
         ↓
    Validate image quality (blank check)
         ↓
    _preprocess_for_ocr() → _save_debug_image()
         ↓
    _extract_with_psm_comparison() (test PSM 3 & 6)
         ↓
    _is_garbage_text() (detect nonsensical output)
         ↓
    [If garbage] → Fallback to lang='eng'
         ↓
    [If still garbage] → Return empty with error
         ↓
    [If valid] → Return OCRResult with text
```

**Data Flow:**
1. User provides image and config with `lang='eng+chi_sim+rus+ell'`
2. `__init__` validates languages → filters to installed packs only
3. `extract_text` receives image, validates not blank
4. Image preprocessed (grayscale → CLAHE → binary)
5. Debug image saved to `temp/debug_ocr/`
6. Both PSM 3 and PSM 6 tested, best confidence selected
7. Result checked for garbage patterns
8. If garbage detected → retry with `lang='eng'`
9. If still garbage → return empty string with error
10. If valid → return OCRResult with text and confidence

**Defensive Layers:**
- **Layer 1**: Language pack validation (prevent missing .traineddata errors)
- **Layer 2**: Image quality validation (prevent blank/corrupted input)
- **Layer 3**: Debug image saving (enable troubleshooting)
- **Layer 4**: PSM mode comparison (prevent layout mismatch)
- **Layer 5**: Garbage detection (identify nonsensical output)
- **Layer 6**: Fallback mechanism (recover with lang='eng')
- **Layer 7**: Detailed logging (diagnostic information)

## Testing Strategy

### Validation Approach

The testing strategy follows a two-phase approach: first, surface counterexamples that demonstrate the bug on unfixed code, then verify the fix works correctly and preserves existing behavior.

### Exploratory Bug Condition Checking

**Goal**: Surface counterexamples that demonstrate the bug BEFORE implementing the fix. Confirm or refute the root cause analysis. If we refute, we will need to re-hypothesize.

**Test Plan**: Create test scenarios with missing language packs, corrupted images, and PSM mismatches. Run OCR extraction on UNFIXED code to observe failures and understand the root cause.

**Test Cases**:
1. **Missing Language Pack Test**: Configure `lang='eng+chi_sim+rus+fake_lang'` where `fake_lang.traineddata` doesn't exist (will fail on unfixed code - may crash or return garbage)
2. **Blank Image Test**: Provide all-white or all-black image to OCR (will fail on unfixed code - returns garbage or crashes)
3. **Corrupted ROI Test**: Provide image with invalid ROI coordinates (will fail on unfixed code - returns garbage)
4. **PSM Mismatch Test**: Process simple single-column label with PSM 3 (may fail on unfixed code - over-segmentation produces garbage)
5. **Low Confidence Test**: Process very blurry image (will fail on unfixed code - returns garbage with low confidence)

**Expected Counterexamples**:
- Missing language packs cause Tesseract to fail silently and return garbage
- Blank images produce nonsensical character sequences
- No debug images saved for troubleshooting
- No fallback mechanism when multilingual extraction fails
- Possible causes: no language validation, no image quality check, no garbage detection

### Fix Checking

**Goal**: Verify that for all inputs where the bug condition holds, the fixed function produces the expected behavior.

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition(input) DO
  result := extractText_fixed(input)
  ASSERT (result.isGarbage = false) AND
         (result.text = "" OR result.isReadableText = true) AND
         (result.errorHandling = "graceful") AND
         (result.debugImageSaved = true) AND
         (result.diagnosticLogging = "detailed")
END FOR
```

**Test Plan**: After implementing fix, run same test cases and verify graceful error handling.

**Test Cases**:
1. **Missing Language Pack Test**: Verify system detects missing pack, logs warning, filters to valid languages
2. **Blank Image Test**: Verify system detects blank image, returns empty string with clear error message
3. **Corrupted ROI Test**: Verify system detects invalid image, returns error instead of garbage
4. **PSM Comparison Test**: Verify system tests both PSM 3 and PSM 6, selects best result
5. **Fallback Test**: Verify system falls back to `lang='eng'` when multilingual extraction produces garbage
6. **Debug Image Test**: Verify preprocessed images are saved to `temp/debug_ocr/`
7. **Logging Test**: Verify detailed diagnostic information is logged (Tesseract command, confidence, PSM mode)

### Preservation Checking

**Goal**: Verify that for all inputs where the bug condition does NOT hold, the fixed function produces the same result as the original function.

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition(input) DO
  ASSERT extractText_original(input) = extractText_fixed(input)
END FOR
```

**Testing Approach**: Property-based testing is recommended for preservation checking because:
- It generates many test cases automatically across the input domain
- It catches edge cases that manual unit tests might miss
- It provides strong guarantees that behavior is unchanged for all non-buggy inputs

**Test Plan**: Observe behavior on UNFIXED code first for valid inputs, then write property-based tests capturing that behavior.

**Test Cases**:
1. **Valid English Label Preservation**: Observe that single-column English labels extract correctly on unfixed code, then write test to verify this continues after fix
2. **Performance Preservation**: Observe that OCR completes in < 400ms on unfixed code, then write test to verify this continues after fix (note: PSM comparison may add ~100-200ms)
3. **Text Similarity Preservation**: Observe that Levenshtein distance calculation works correctly on unfixed code, then write test to verify this continues after fix
4. **Template Creation Preservation**: Observe that template creation workflow works correctly on unfixed code, then write test to verify this continues after fix

### Unit Tests

- Test `_get_available_languages()` correctly parses `tesseract --list-langs` output
- Test `_validate_and_filter_languages()` filters out missing language packs
- Test `_save_debug_image()` creates `temp/debug_ocr/` directory and saves images
- Test `_is_garbage_text()` correctly identifies nonsensical character sequences
- Test `_extract_with_psm_comparison()` tests both PSM 3 and PSM 6, selects best
- Test blank image detection (mean intensity < 10 or > 245)
- Test fallback mechanism when garbage detected
- Test edge cases (empty string, all special characters, mixed case)

### Property-Based Tests

- Generate random valid label images and verify extraction remains unchanged
- Generate random language configurations and verify validation logic works
- Generate random image quality levels and verify appropriate error handling
- Test across many PSM mode combinations to verify comparison logic

### Integration Tests

- Test full OCR workflow with missing language packs (should fallback gracefully)
- Test full OCR workflow with corrupted images (should return error, not garbage)
- Test full OCR workflow with valid multilingual labels (should extract correctly)
- Test debug image saving across multiple OCR calls
- Test that template creation workflow handles OCR errors gracefully
- Test visual feedback and error messages in UI when OCR fails

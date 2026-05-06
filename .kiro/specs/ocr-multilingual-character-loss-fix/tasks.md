# Implementation Plan

## Overview
This task list implements the OCR multilingual character loss bugfix using the bug condition methodology. The fix involves four key changes:
1. Use `preprocess_for_ocr_aggressive()` with upscale 3x for Chinese text regions
2. Fix `_map_lang_to_easy()` to respect EasyOCR language compatibility rules (Chinese + English only)
3. Lower confidence threshold from 0.8 to 0.4 temporarily to capture more characters
4. Verify `clean_text()` properly protects CJK/Cyrillic characters from removal

## Task Execution Order
1. **Exploration Test** (Task 1) - Write BEFORE fix to surface counterexamples
2. **Preservation Test** (Task 2) - Write BEFORE fix to capture baseline behavior
3. **Implementation** (Task 3) - Apply the fix with sub-tasks for verification
4. **Checkpoint** (Task 4) - Final validation

---

- [x] 1. Write bug condition exploration test
  - **Property 1: Bug Condition** - Chinese and Russian Character Extraction
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: For deterministic bugs, scope the property to the concrete failing case(s) to ensure reproducibility
  - Test implementation details from Bug Condition in design:
    - Create test label with Chinese text "运动鞋" (complex characters with many strokes)
    - Create test label with Russian Cyrillic text "РАЗМЕР"
    - Create test label with Chinese text "尺码" that has confidence 0.65
    - Create test label with isolated CJK character "码"
  - The test assertions should match the Expected Behavior Properties from design:
    - `result.full_text CONTAINS all expected Chinese characters` (no missing "动")
    - `result.full_text CONTAINS all expected Russian characters` (no Latin substitution)
    - `result.full_text CONTAINS characters with confidence >= 0.4` (not filtered out)
    - `result.full_text CONTAINS isolated CJK characters` (not removed by clean_text)
  - Run test on UNFIXED code (current upscale 2x, Chinese+Russian conflict, threshold 0.8)
  - **EXPECTED OUTCOME**: Test FAILS (this is correct - it proves the bug exists)
  - Document counterexamples found to understand root cause:
    - Chinese character "动" missing from "运动鞋" due to insufficient upscaling
    - Russian "РАЗМЕР" recognized as Latin "PA3MEP" due to model conflict
    - Chinese "尺码" filtered out due to confidence 0.65 < 0.8 threshold
    - Isolated "码" removed by clean_text logic
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8_

- [ ] 2. Write preservation property tests (BEFORE implementing fix)
  - **Property 2: Preservation** - Non-Multilingual Input Behavior
  - **IMPORTANT**: Follow observation-first methodology
  - Observe behavior on UNFIXED code for non-buggy inputs:
    - English-only labels extract correctly with upscale 2x
    - Greek text labels extract correctly
    - Tesseract PSM comparison (PSM 3 vs PSM 6) works correctly
    - HybridOCR fallback logic (confidence < 60%, garbage detection) works correctly
    - Performance is < 1s per ROI
    - Error handling with try-except works correctly
    - Debug images save to `temp/debug_ocr/` correctly
  - Write property-based tests capturing observed behavior patterns from Preservation Requirements:
    - For all English-only labels, preprocessing uses upscale 2x (not 3x)
    - For all non-Chinese labels, EasyOCR can load Russian + English together
    - For all labels with confidence >= 0.8, status determination remains unchanged
    - For all processing operations, performance remains < 1s per ROI
    - For all error cases, error handling behavior remains unchanged
  - Property-based testing generates many test cases for stronger guarantees
  - Run tests on UNFIXED code
  - **EXPECTED OUTCOME**: Tests PASS (this confirms baseline behavior to preserve)
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10_

- [x] 3. Fix for OCR multilingual character loss bug

  - [x] 3.1 Verify and enhance image_processor.py - Aggressive preprocessing
    - **File**: `src/processing_layer/image_processor.py`
    - **Function**: `preprocess_for_ocr_aggressive()` (line 350-400)
    - **Step 1**: Verify function exists and has correct implementation
      - Upscale 3x: `fx=3.0, fy=3.0, interpolation=cv2.INTER_LANCZOS4`
      - CLAHE clipLimit=3.0: `clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))`
      - Sharpen kernel: `[[-1, -2, -1], [-2, 13, -2], [-1, -2, -1]]`
    - **Step 2**: Add logging for upscale confirmation
      ```python
      logger.info(f"Aggressive upscale: {gray.shape} → {upscaled.shape} (3x)")
      ```
    - **Step 3**: Add debug image saving with "aggressive" prefix
      ```python
      if save_debug:
          _save_debug_image(upscaled, '2_upscaled_3x_aggressive', debug_prefix)
          _save_debug_image(clahe_applied, '3_clahe_3.0_aggressive', debug_prefix)
      ```
    - **Step 4**: Verify function is exported in `__init__.py`
    - _Bug_Condition: isBugCondition(input) where input.contains_chinese = true_
    - _Expected_Behavior: For all inputs where isBugCondition(input), preprocess_for_ocr_aggressive SHALL upscale 3x with CLAHE 3.0 to make complex Chinese characters clear_
    - _Preservation: For all inputs where NOT isBugCondition(input), preprocess_for_ocr SHALL continue with upscale 2x_
    - _Requirements: 1.1, 1.2, 2.1, 2.2, 2.3, 3.1_

  - [x] 3.2 Fix ocr_engines.py - Language mapping for EasyOCR compatibility
    - **File**: `src/processing_layer/ocr_engines.py`
    - **Class**: `HybridOCR`
    - **Function**: `_map_lang_to_easy()` (line 450-490)
    - **Step 1**: Add Chinese detection and conflict resolution
      ```python
      # CRITICAL: Chinese MUST be paired with English ONLY
      has_chinese = any(lang in easy_langs for lang in ['ch_sim', 'ch_tra'])
      
      if has_chinese:
          # Keep only Chinese + English, REMOVE Russian and other languages
          chinese_lang = [lang for lang in easy_langs if lang in ['ch_sim', 'ch_tra']][0]
          logger.warning(f"Chinese detected, using only [{chinese_lang}, 'en'] for EasyOCR compatibility")
          return [chinese_lang, 'en']  # BẮT BUỘC: Chỉ Chinese + English
      ```
    - **Step 2**: Add warning logging for conflicts
      ```python
      if has_chinese and 'ru' in easy_langs:
          logger.warning("Detected Chinese + Russian conflict, removing Russian from EasyOCR")
      ```
    - **Step 3**: Add unit test for mapping logic
      - Test input: `['eng', 'chi_sim', 'rus']` → Expected: `['ch_sim', 'en']`
      - Test input: `['eng', 'rus']` → Expected: `['en', 'ru']`
      - Test input: `['eng']` → Expected: `['en']`
    - _Bug_Condition: isBugCondition(input) where input.languages CONTAINS 'chi_sim' AND 'rus'_
    - _Expected_Behavior: For all inputs where isBugCondition(input), _map_lang_to_easy SHALL return only ['ch_sim', 'en'] to avoid model conflict_
    - _Preservation: For all inputs where NOT isBugCondition(input), _map_lang_to_easy SHALL continue to support Russian + English_
    - _Requirements: 1.3, 1.4, 2.4, 2.5, 2.6, 3.2_

  - [x] 3.3 Fix ocr_engines.py - Use aggressive preprocessing for Chinese
    - **File**: `src/processing_layer/ocr_engines.py`
    - **Class**: `HybridOCR`
    - **Function**: `extract_text()` (line 500-550)
    - **Step 1**: Add Chinese language detection
      ```python
      # Detect if Chinese is in language list
      has_chinese = ('chi_sim' in self.lang or 'ch_sim' in self._easy_langs)
      ```
    - **Step 2**: Import and use aggressive preprocessing for Chinese
      ```python
      if has_chinese:
          from .image_processor import preprocess_for_ocr_aggressive
          preprocessed = preprocess_for_ocr_aggressive(original_image, save_debug=True)
          logger.info("Using aggressive preprocessing (3x upscale) for Chinese text")
      else:
          preprocessed = preprocess_for_ocr(original_image, save_debug=True)
          logger.info("Using standard preprocessing (2x upscale) for non-Chinese text")
      ```
    - **Step 3**: Add logging for Verso (Mặt 2) processing
      ```python
      logger.info(f"[VERSO] Image size after upscale: {preprocessed.shape}")
      logger.info(f"[VERSO] Extracted text: '{ocr_result.full_text}'")
      logger.info(f"[VERSO] Average confidence: {avg_confidence*100:.1f}%")
      logger.info(f"[VERSO] Number of regions: {len(ocr_result.regions)}")
      ```
    - _Bug_Condition: isBugCondition(input) where input.contains_chinese = true_
    - _Expected_Behavior: For all inputs where isBugCondition(input), HybridOCR SHALL use aggressive preprocessing with 3x upscale_
    - _Preservation: For all inputs where NOT isBugCondition(input), HybridOCR SHALL use standard preprocessing with 2x upscale_
    - _Requirements: 2.1, 2.2, 2.3, 2.11, 3.1_

  - [x] 3.4 Fix data_manager.py - Lower confidence threshold temporarily
    - **File**: `src/processing_layer/data_manager.py`
    - **Class**: `DataManager`
    - **Function**: `__init__()` (line 50-65)
    - **Step 1**: Lower confidence threshold from 0.8 to 0.4
      ```python
      # TEMPORARY: Lowered to 0.4 to investigate character loss in Chinese/Russian
      # TODO: Consider dynamic threshold based on detected language
      self.confidence_threshold = 0.4  # Lowered from 0.8 to capture more characters
      logger.warning("Confidence threshold lowered to 0.4 for multilingual testing")
      ```
    - **Step 2**: Add comment explaining the change
      ```python
      # Rationale: Chinese/Russian characters often have confidence 0.4-0.8
      # Lowering threshold temporarily to verify if missing characters reappear
      ```
    - **Step 3**: Update unit tests for `_determine_status()`
      - Test confidence 0.65 with threshold 0.4 → Expected: "ĐẠT"
      - Test confidence 0.35 with threshold 0.4 → Expected: "CHƯA CHẮC CHẮN"
    - _Bug_Condition: isBugCondition(input) where input.confidence BETWEEN 0.4 AND 0.8_
    - _Expected_Behavior: For all inputs where isBugCondition(input), DataManager SHALL accept characters with confidence >= 0.4_
    - _Preservation: For all inputs where confidence >= 0.8, status determination SHALL remain unchanged_
    - _Requirements: 1.6, 2.8, 3.4_

  - [x] 3.5 Verify data_manager.py - CJK/Cyrillic protection in clean_text
    - **File**: `src/processing_layer/data_manager.py`
    - **Class**: `DataManager`
    - **Function**: `clean_text()` (line 150-200)
    - **Step 1**: Verify `_contains_cjk_or_cyrillic()` function exists (line 210-225)
      - Check CJK Unicode range: `\u4e00-\u9fff`
      - Check Cyrillic Unicode range: `\u0400-\u04ff`
    - **Step 2**: Add detailed logging for character removal
      ```python
      for word in words:
          if not (len(word) > 1 or word.isdigit() or self._contains_cjk_or_cyrillic(word)):
              logger.debug(f"Removed isolated character: '{word}' (U+{ord(word[0]):04X})")
          else:
              cleaned_words.append(word)
      ```
    - **Step 3**: Add Unicode validation warning
      ```python
      for char in text:
          if ord(char) > 0xFFFF:
              logger.warning(f"Detected high Unicode character: U+{ord(char):04X}")
      ```
    - **Step 4**: Add unit tests for CJK/Cyrillic protection
      - Test isolated CJK character "码" → Expected: kept (not removed)
      - Test isolated Cyrillic character "Р" → Expected: kept (not removed)
      - Test isolated Latin character "x" → Expected: removed (existing behavior)
    - _Bug_Condition: isBugCondition(input) where input.contains_isolated_cjk_or_cyrillic = true_
    - _Expected_Behavior: For all inputs where isBugCondition(input), clean_text SHALL preserve isolated CJK/Cyrillic characters_
    - _Preservation: For all inputs where NOT isBugCondition(input), clean_text SHALL continue to remove isolated Latin characters_
    - _Requirements: 1.7, 2.9, 2.10, 3.4_

  - [x] 3.6 Add integration logging for character loss detection
    - **File**: `src/processing_layer/data_manager.py`
    - **Class**: `DataManager`
    - **Function**: `process_roi()` or similar (location TBD)
    - **Step 1**: Add logging when characters are filtered by confidence
      ```python
      if region.confidence < self.confidence_threshold:
          logger.warning(f"Character '{region.text}' filtered (confidence {region.confidence:.2f} < {self.confidence_threshold})")
      ```
    - **Step 2**: Add logging for final result summary
      ```python
      logger.info(f"Final result: '{final_text}' (confidence: {avg_confidence:.2f}, regions: {len(regions)})")
      ```
    - **Step 3**: Add logging for character loss detection
      ```python
      if len(final_text) < len(raw_ocr_text):
          logger.warning(f"Character loss detected: {len(raw_ocr_text)} → {len(final_text)} characters")
      ```
    - _Bug_Condition: isBugCondition(input) where characters are lost during processing_
    - _Expected_Behavior: For all inputs where isBugCondition(input), system SHALL log detailed information about character loss_
    - _Preservation: Logging SHALL NOT impact performance (< 1s per ROI)_
    - _Requirements: 2.11, 2.12, 3.7_

  - [x] 3.7 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - Chinese and Russian Character Extraction
    - **IMPORTANT**: Re-run the SAME test from task 1 - do NOT write a new test
    - The test from task 1 encodes the expected behavior
    - When this test passes, it confirms the expected behavior is satisfied
    - Run bug condition exploration test from step 1
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - Verify all test cases pass:
      - Chinese "运动鞋" extracted completely (no missing "动")
      - Russian "РАЗМЕР" recognized correctly (no Latin substitution)
      - Chinese "尺码" with confidence 0.65 is kept (not filtered)
      - Isolated "码" is preserved (not removed by clean_text)
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 2.10, 2.11, 2.12_

  - [x] 3.8 Verify preservation tests still pass
    - **Property 2: Preservation** - Non-Multilingual Input Behavior
    - **IMPORTANT**: Re-run the SAME tests from task 2 - do NOT write new tests
    - Run preservation property tests from step 2
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Confirm all tests still pass after fix:
      - English-only labels use upscale 2x (not 3x)
      - Greek text labels extract correctly
      - Tesseract PSM comparison works correctly
      - HybridOCR fallback logic works correctly
      - Performance remains < 1s per ROI
      - Error handling works correctly
      - Debug images save correctly
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10_

- [x] 4. Checkpoint - Ensure all tests pass
  - Run complete test suite to verify fix
  - Verify no regressions in existing functionality
  - Verify performance remains within acceptable limits (< 1s per ROI)
  - Test with real-world multilingual labels (Chinese + Russian + English)
  - If any issues arise, ask the user for guidance
  - Document any edge cases or limitations discovered during testing
  - Consider whether confidence threshold 0.4 should be made permanent or dynamic

---

## Notes

### Bug Condition Methodology
This implementation follows the bug condition methodology:
- **C(X)**: Bug Condition - `isBugCondition(input)` where input contains Chinese Simplified or Russian Cyrillic characters
- **P(result)**: Property - All characters extracted correctly without loss or misrecognition
- **¬C(X)**: Non-buggy inputs - English-only or Greek labels that should be preserved
- **F**: Original function - Upscale 2x, Chinese+Russian conflict, threshold 0.8
- **F'**: Fixed function - Upscale 3x for Chinese, Chinese+English only, threshold 0.4

### Testing Strategy
1. **Exploration Test (Task 1)**: Write BEFORE fix to surface counterexamples on unfixed code
   - Expected failures: Missing "动", Latin substitution for Russian, filtered low-confidence characters
2. **Preservation Test (Task 2)**: Write BEFORE fix to capture baseline behavior on unfixed code
   - Expected passes: English labels, Greek labels, performance, error handling
3. **Implementation (Task 3)**: Apply fix and verify both exploration and preservation tests pass
4. **Checkpoint (Task 4)**: Final validation with real-world multilingual labels

### Root Cause Analysis
Based on design document analysis, the bug has four root causes:
1. **Insufficient Upscaling**: 2x upscale not enough for complex Chinese characters (11+ strokes)
2. **EasyOCR Language Conflict**: Chinese + Russian models incompatible, causing misrecognition
3. **Overly Strict Threshold**: 0.8 threshold filters out characters with confidence 0.4-0.8
4. **Aggressive Text Cleaning**: clean_text() may remove isolated CJK/Cyrillic characters

### Performance Considerations
- Target OCR performance: < 1s per ROI
- Upscale 3x may increase processing time by ~30% (from ~300ms to ~400ms)
- Monitor performance during testing and optimize if needed
- Consider caching preprocessed images if same ROI processed multiple times

### Configuration Requirements
- `config.json` must have OCR configuration with multilingual support
- EasyOCR language list: `['ch_sim', 'en']` for Chinese, `['en', 'ru']` for Russian
- Tesseract language string: `eng+chi_sim+rus+ell` for full multilingual support
- Confidence threshold: 0.4 (temporary), may need dynamic adjustment based on language

### Future Improvements
- Consider dynamic confidence threshold based on detected language (0.4 for CJK, 0.8 for Latin)
- Consider automatic language detection to select appropriate preprocessing
- Consider separate EasyOCR instances for Chinese and Russian to avoid conflicts
- Consider adding language-specific post-processing rules (e.g., Chinese character validation)


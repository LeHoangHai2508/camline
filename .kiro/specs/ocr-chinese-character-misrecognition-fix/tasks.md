# Implementation Plan - Chinese OCR Character Misrecognition Fix

## Overview

This implementation plan follows the bugfix workflow with bug condition methodology:
- **Bug Condition (C)**: Traditional Chinese characters misrecognized due to excessive preprocessing (sharpening + high CLAHE)
- **Expected Behavior (P)**: Chinese text like "越南製造" recognized correctly with softened preprocessing and paragraph mode
- **Preservation (¬C)**: Russian/English recognition must remain unchanged

**Performance Constraint**: Must maintain 9-11s processing time (no significant regression from baseline).

---

## Task List

- [ ] 1. Write bug condition exploration test
  - **Property 1: Bug Condition** - Chinese Character Misrecognition with Excessive Preprocessing
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: For deterministic bugs, scope the property to the concrete failing case(s) to ensure reproducibility
  - Test implementation details from Bug Condition in design:
    - Process Traditional Chinese label with "越南製造" using current `preprocess_for_ocr_aggressive`
    - Verify that current preprocessing applies sharpening (breaks strokes)
    - Verify that current preprocessing uses CLAHE clipLimit=2.0 (over-enhances)
    - Verify that EasyOCR runs without paragraph mode (fragments characters)
    - Assert that OCR result contains garbage characters like "趱南" instead of "越南"
  - The test assertions should match the Expected Behavior Properties from design:
    - After fix: Chinese text "越南製造" should be recognized correctly
    - After fix: No garbage characters should appear in output
    - After fix: Multi-character text should be recognized as unified blocks
  - Run test on UNFIXED code
  - **EXPECTED OUTCOME**: Test FAILS (this is correct - it proves the bug exists)
  - Document counterexamples found to understand root cause:
    - Which characters are misrecognized? (e.g., "越" → "趱")
    - Is text fragmented? (e.g., "越 南 製 造" instead of "越南製造")
    - What is the confidence score? (likely low due to misrecognition)
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.1, 1.2, 1.3, 1.4_

- [ ] 2. Write preservation property tests (BEFORE implementing fix)
  - **Property 2: Preservation** - Non-Chinese Text Recognition Unchanged
  - **IMPORTANT**: Follow observation-first methodology
  - Observe behavior on UNFIXED code for non-buggy inputs:
    - Test Russian Cyrillic label "РАЗМЕР" with current preprocessing
    - Test English-only label "SIZE LARGE" with current preprocessing
    - Test Russian + English label "РАЗМЕР SIZE" with double-pass OCR
    - Document observed outputs and processing times
  - Write property-based tests capturing observed behavior patterns from Preservation Requirements:
    - Property: For all Russian-only labels, OCR result matches observed baseline behavior
    - Property: For all English-only labels, OCR result matches observed baseline behavior
    - Property: For all Russian + English labels, double-pass merge produces clean output without duplication
    - Property: Processing time remains within 9-11s range (no regression)
  - Property-based testing generates many test cases for stronger guarantees
  - Run tests on UNFIXED code
  - **EXPECTED OUTCOME**: Tests PASS (this confirms baseline behavior to preserve)
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7_

- [ ] 3. Fix for Chinese OCR Character Misrecognition

  - [x] 3.1 Modify `image_processor.py` - Soften preprocessing for Chinese
    - **File**: `src/processing_layer/image_processor.py`
    - **Function**: `preprocess_for_ocr_aggressive()` (line 350-450)
    - **Change 1**: Disable sharpening completely
      - Remove sharpening kernel application: `sharpen_kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])`
      - Skip `cv2.filter2D(upscaled, -1, sharpen_kernel)` step
      - Use `upscaled` image directly for next step (denoising)
      - Add log: `logger.info("Skipped sharpening for Chinese (preserves stroke integrity)")`
    - **Change 2**: Reduce CLAHE clipLimit from 2.0 to 1.2
      - Change: `clahe = cv2.createCLAHE(clipLimit=1.2, tileGridSize=(8, 8))`
      - Apply CLAHE to `upscaled` (not `sharpened` since sharpening is removed)
      - Add log: `logger.info("Applied gentle CLAHE (clipLimit=1.2) for Chinese")`
    - **Change 3**: Update debug image labels
      - Change: `_save_debug_image(upscaled, '2_upscaled_3x_no_sharpen', debug_prefix)`
      - Change: `_save_debug_image(enhanced, '3_clahe_1.2_gentle', debug_prefix)`
    - **Change 4**: Update function docstring
      - Document: "NO sharpening (preserves smooth strokes)"
      - Document: "Gentle CLAHE (clipLimit=1.2) for contrast without distortion"
      - Document: "Specifically designed for Traditional Chinese characters with complex strokes"
    - _Bug_Condition: isBugCondition(input) where input.language IN ['chi_tra', 'ch_tra'] AND preprocess_uses_sharpening(input.image) AND preprocess_uses_high_clahe(input.image, clipLimit >= 2.0)_
    - _Expected_Behavior: Softened preprocessing preserves Chinese character stroke integrity without fragmentation_
    - _Preservation: Russian/English preprocessing with standard preprocess_for_ocr (2x upscale) remains unchanged_
    - _Requirements: 2.1, 2.2_

  - [x] 3.2 Modify `ocr_engines.py` - Enable paragraph mode for Chinese (EasyOCREngine)
    - **File**: `src/processing_layer/ocr_engines.py`
    - **Class**: `EasyOCREngine`
    - **Function**: `extract_text()` (line 280-350)
    - **Change 1**: Detect Chinese language in language list
      - Add: `has_chinese = any(lang in self.lang_list for lang in ['ch_tra', 'ch_sim'])`
    - **Change 2**: Enable paragraph mode conditionally
      - If `has_chinese`:
        - Call: `results = self.reader.readtext(image, paragraph=True, y_ths=-0.5)`
        - Add log: `logger.info("Enabled paragraph mode for Chinese (contextual recognition)")`
      - Else:
        - Call: `results = self.reader.readtext(image)` (standard mode)
        - Add log: `logger.info("EasyOCR paragraph mode: DISABLED (standard)")`
    - **Change 3**: Add logging for paragraph mode status
      - Log paragraph mode activation status before readtext call
      - Log: `logger.info(f"EasyOCR paragraph mode: {'ENABLED' if has_chinese else 'DISABLED'} (y_ths=-0.5)")`
    - _Bug_Condition: isBugCondition(input) where easyocr_paragraph_mode_disabled() AND input.language IN ['chi_tra', 'ch_sim']_
    - _Expected_Behavior: Paragraph mode enables contextual recognition for multi-character Chinese text like "越南製造"_
    - _Preservation: Non-Chinese text continues to use standard mode without paragraph parameters_
    - _Requirements: 2.3, 2.4_

  - [x] 3.3 Modify `ocr_engines.py` - Add language filtering helpers (HybridOCR)
    - **File**: `src/processing_layer/ocr_engines.py`
    - **Class**: `HybridOCR`
    - **Location**: Add new methods after `_should_fallback_to_tesseract()` method (around line 750)
    - **Change 1**: Add `_filter_cjk_and_english()` method
      - Filter text to keep only CJK characters (U+4E00-U+9FFF)
      - Keep English letters (A-Z, a-z)
      - Keep digits and common punctuation (space, .,;:!?-)
      - Return filtered text stripped of whitespace
      - Add docstring explaining CJK + English filtering purpose
    - **Change 2**: Add `_filter_cyrillic()` method
      - Filter text to keep only Cyrillic characters (U+0400-U+04FF)
      - Keep digits and spaces
      - Return filtered text stripped of whitespace
      - Add docstring explaining Cyrillic-only filtering purpose
    - **Implementation Reference**: See design document section "File 3: Language Filtering Helper Functions" for complete pseudocode
    - _Bug_Condition: Double-pass merge without language filtering causes duplication when Pass 2 re-extracts Chinese/English_
    - _Expected_Behavior: Language-specific filtering prevents duplication by isolating CJK+English (Pass 1) and Cyrillic (Pass 2)_
    - _Preservation: Single-pass OCR (non-multilingual) does not use filtering, remains unchanged_
    - _Requirements: 2.5, 2.6_

  - [x] 3.4 Modify `ocr_engines.py` - Apply language filtering in double-pass merge (HybridOCR)
    - **File**: `src/processing_layer/ocr_engines.py`
    - **Class**: `HybridOCR`
    - **Function**: `_extract_text_double_pass()` (line 840-980)
    - **Change 1**: Apply CJK + English filtering in Pass 1 (EasyOCR)
      - After `easy_result = self.easy.extract_text(preprocessed_chinese, roi=None)`
      - Add: `filtered_text = self._filter_cjk_and_english(easy_result.full_text)`
      - Update logging:
        - Log: `logger.info("Language filtering: CJK + English ONLY")`
        - Log: `logger.info(f"✓ Pass 1 SUCCESS (before filter): '{easy_result.full_text}'")`
        - Log: `logger.info(f"✓ Pass 1 SUCCESS (after filter): '{filtered_text}'")`
      - Use `filtered_text` instead of `easy_result.full_text` for merge
      - Check if `filtered_text` is not empty before adding to `all_text_parts`
    - **Change 2**: Apply Cyrillic-only filtering in Pass 2 (Tesseract)
      - After `russian_result = tesseract_russian.extract_text(preprocessed_russian, roi=None)`
      - Add: `filtered_cyrillic = self._filter_cyrillic(russian_result.full_text)`
      - Update logging:
        - Log: `logger.info("Language filtering: Cyrillic ONLY (prevents duplication)")`
        - Log: `logger.info(f"✓ Pass 2 SUCCESS (before filter): '{russian_result.full_text}'")`
        - Log: `logger.info(f"✓ Pass 2 SUCCESS (after filter): '{filtered_cyrillic}'")`
      - Filter regions: `cyrillic_regions = [r for r in russian_result.regions if any('\u0400' <= c <= '\u04ff' for c in r.text)]`
      - Use `filtered_cyrillic` and `cyrillic_regions` for merge
      - Check if `filtered_cyrillic` is not empty before adding to `all_text_parts`
    - **Change 3**: Update merge completion logging
      - Log Pass 1 filtered result: `logger.info(f"  Pass 1 (CJK + English): {all_text_parts[0] if len(all_text_parts) > 0 else 'N/A'}")`
      - Log Pass 2 filtered result: `logger.info(f"  Pass 2 (Cyrillic only): {all_text_parts[1] if len(all_text_parts) > 1 else 'N/A'}")`
      - Log final merged text with language filtering note
    - _Bug_Condition: Merge logic without language filtering causes duplicate text when both passes extract overlapping character sets_
    - _Expected_Behavior: Language-filtered merge produces clean, non-duplicated multilingual output_
    - _Preservation: Single-pass OCR does not use merge logic, remains unchanged_
    - _Requirements: 2.5, 2.6, 2.7_

  - [ ] 3.5 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - Chinese Character Recognition with Softened Preprocessing
    - **IMPORTANT**: Re-run the SAME test from task 1 - do NOT write a new test
    - The test from task 1 encodes the expected behavior
    - When this test passes, it confirms the expected behavior is satisfied
    - Run bug condition exploration test from step 1
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - Verify test assertions:
      - Chinese text "越南製造" is recognized correctly (no garbage characters)
      - No fragmentation (text recognized as unified blocks, not individual characters)
      - Confidence score is acceptable (>60%)
      - Processing time is within acceptable range (9-11s for double-pass)
    - Document test results:
      - What is the recognized text? (should be "越南製造")
      - What is the confidence score?
      - What is the processing time?
    - _Requirements: Expected Behavior Properties 2.1, 2.2, 2.3, 2.4_

  - [ ] 3.6 Verify preservation tests still pass
    - **Property 2: Preservation** - Non-Chinese Text Recognition Unchanged
    - **IMPORTANT**: Re-run the SAME tests from task 2 - do NOT write new tests
    - Run preservation property tests from step 2
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Verify preservation test assertions:
      - Russian Cyrillic recognition works correctly (matches baseline)
      - English-only recognition works correctly (matches baseline)
      - Russian + English double-pass produces clean output (no duplication)
      - Processing time remains within acceptable range (no significant regression)
    - Confirm all tests still pass after fix (no regressions)
    - Document any deviations from baseline behavior
    - _Requirements: Preservation Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7_

- [ ] 4. Integration testing with real label image
  - Test with actual Decathlon label containing "越南製造"
  - Verify complete pipeline:
    - Load label image from `data/images/` or test dataset
    - Apply softened preprocessing (3x upscale, no sharpening, CLAHE 1.2)
    - Run EasyOCR with paragraph mode enabled
    - Verify OCR result contains "越南製造" without garbage characters
    - Verify processing time is within 9-11s range
  - Test edge cases:
    - Mixed script label: "越南製造 РАЗМЕР" (Chinese + Russian)
    - Verify no duplication in merged output
    - Verify language filtering works correctly (CJK+English from Pass 1, Cyrillic from Pass 2)
  - Document results:
    - Recognized text for each test case
    - Confidence scores
    - Processing times
    - Any unexpected behavior or edge cases discovered
  - _Requirements: All requirements (2.1-2.7, 3.1-3.7)_

- [ ] 5. Checkpoint - Ensure all tests pass
  - Ensure all tests pass (bug condition test, preservation tests, integration tests)
  - Verify no regressions in existing functionality
  - Verify performance constraint met (9-11s processing time)
  - Ask the user if questions arise or if additional testing is needed
  - Document final test results and any observations

---

## Performance Monitoring

**Baseline**: ~9-10s for double-pass OCR (Chinese + Russian)

**Expected Impact**:
- Removing sharpening: -50ms per pass (~100ms total savings)
- Paragraph mode overhead: +100-200ms for Pass 1
- Language filtering overhead: <5ms total
- **Net Expected**: 9-11s (within acceptable range)

**Alert Threshold**: >12s (20% regression) - requires investigation

---

## Notes

- **Bug Condition Methodology**: This workflow uses C(X) for bug condition, P(result) for expected behavior, ¬C(X) for preservation
- **Test-First Approach**: Write exploration test BEFORE fix to confirm bug exists
- **Observation-First Preservation**: Observe unfixed behavior first, then write tests to preserve it
- **Property-Based Testing**: Recommended for preservation checking to generate many test cases automatically
- **Performance Constraint**: Must maintain 9-11s processing time (no significant regression from baseline)

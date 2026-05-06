# Implementation Plan

## Overview

This implementation plan follows the exploratory bugfix workflow with property-based testing. The tasks are ordered to explore the bug BEFORE implementing the fix, ensuring we understand the root cause through concrete counterexamples.

**Key Context:**
- User has confirmed ALL language packs installed (161 total including rus, chi_sim, ell)
- Root cause is likely PSM mode mismatch or image preprocessing issues
- Priority: PSM comparison, debug images, garbage detection

---

## Phase 1: Exploration Tests (BEFORE Fix)

- [ ] 1. Write bug condition exploration test - PSM Mode Comparison
  - **Property 1: Bug Condition** - Garbage Output with PSM 3 vs PSM 6
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples demonstrating PSM mode mismatch causes garbage output
  - **Scoped PBT Approach**: Test with actual Decathlon label that produces garbage
  - Test implementation:
    - Load the problematic Decathlon label image
    - Extract text with PSM 3 using `lang='eng+chi_sim+rus+ell'`
    - Extract text with PSM 6 using `lang='eng+chi_sim+rus+ell'`
    - Compare outputs and confidence scores
    - Assert: At least one PSM mode should produce readable text (not garbage)
  - Run test on UNFIXED code
  - **EXPECTED OUTCOME**: Test FAILS - both PSM modes produce garbage OR only one works
  - Document counterexamples:
    - Which PSM mode produces better results?
    - What are the confidence scores for each mode?
    - What is the actual garbage output vs expected text?
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.1, 1.2, 2.1, 2.6_

- [ ] 2. Write preservation property tests (BEFORE implementing fix)
  - **Property 2: Preservation** - Valid OCR Input Behavior
  - **IMPORTANT**: Follow observation-first methodology
  - Observe behavior on UNFIXED code for valid inputs:
    - Test 1: Single-column English label with PSM 6 and `lang='eng'`
    - Test 2: High-quality preprocessed image (not blank, not corrupted)
    - Test 3: Text similarity calculation with known text pairs
  - Write property-based tests capturing observed behavior patterns:
    - Property: For all valid English labels with PSM 6, OCR extracts readable text
    - Property: For all non-blank images, OCR returns non-empty result or clear error
    - Property: For all text pairs, similarity score is between 0.0 and 1.0
  - Property-based testing generates many test cases for stronger guarantees
  - Run tests on UNFIXED code
  - **EXPECTED OUTCOME**: Tests PASS (confirms baseline behavior to preserve)
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3, 3.4_

---

## Phase 2: Debug Infrastructure (High Priority)

- [ ] 3. Implement debug image saving mechanism
  - **PRIORITY**: User needs to inspect preprocessed images immediately
  - Add `_save_debug_image()` method to `TesseractOCR` class
  - Implementation details:
    - Create `temp/debug_ocr/` directory if not exists
    - Save images after each preprocessing step:
      - `ocr_debug_{timestamp}_grayscale.png`
      - `ocr_debug_{timestamp}_clahe.png` (if CLAHE applied)
      - `ocr_debug_{timestamp}_binary.png`
    - Include ROI coordinates in filename if ROI specified
    - Add timestamp to prevent overwriting
    - Log filepath for each saved image
  - Update `_preprocess_for_ocr()` to call `_save_debug_image()` after each step
  - Test: Run OCR on Decathlon label, verify images saved to `temp/debug_ocr/`
  - User will inspect images to check if preprocessing loses text clarity
  - _Requirements: 2.4_

- [ ] 4. Implement garbage text detection
  - **PRIORITY**: Core defensive mechanism
  - Add `_is_garbage_text()` method to `TesseractOCR` class
  - Detection logic:
    - Check excessive special characters (> 50% of text)
    - Check random case mixing (e.g., "BYes! BABAR")
    - Check low confidence scores (< 30%)
    - Check for nonsensical character patterns
  - Test with known garbage examples:
    - "D> sei cons BYES! BABAR ee @pecar HLON"
    - "3% Battin ROG A THATS 1% aay "i es a + + BRA"
  - Verify detection returns `True` for garbage, `False` for valid text
  - _Requirements: 2.5_

---

## Phase 3: Core Fix Implementation

- [-] 5. Fix for OCR garbage output after config upgrade

  - [ ] 5.1 Implement language pack validation (defensive layer)
    - Add `_get_available_languages()` method
    - Run `tesseract --list-langs` to detect installed packs
    - Parse output to extract language codes
    - Return list of available languages (e.g., ['eng', 'chi_sim', 'rus'])
    - Add `_validate_and_filter_languages()` method
    - Filter requested languages against available languages
    - Log warning for missing language packs
    - Return filtered language string (e.g., 'eng+chi_sim' if 'ell' missing)
    - Fallback to 'eng' if no valid languages found
    - Update `__init__` to call `_validate_and_filter_languages()`
    - _Bug_Condition: isBugCondition(input) where input.missingLanguageDataFiles = true_
    - _Expected_Behavior: System detects missing packs, logs warning, filters to valid languages_
    - _Preservation: Language validation does not affect valid configurations_
    - _Requirements: 1.3, 2.2_

  - [x] 5.2 Implement blank image detection
    - Add blank image check in `extract_text()` before preprocessing
    - Calculate mean intensity of image
    - If mean < 10 (all black) or mean > 245 (all white), return error
    - Return `OCRResult` with `success=False` and clear error message
    - Log warning with mean intensity value
    - _Bug_Condition: isBugCondition(input) where input.imageQuality = 'blank'_
    - _Expected_Behavior: System detects blank images, returns empty string with error_
    - _Preservation: Blank detection does not affect valid images_
    - _Requirements: 1.5, 2.5_

  - [x] 5.3 Implement dynamic PSM comparison
    - **PRIORITY**: Core fix based on exploration test results
    - Add `_extract_with_psm_comparison()` method
    - Test both PSM 3 and PSM 6 with same language config
    - Use `pytesseract.image_to_data()` to get confidence scores
    - Calculate average confidence for each PSM mode
    - Extract text for each PSM mode
    - Select result with higher confidence score
    - Log comparison results (confidence, text preview, PSM selected)
    - Return tuple: (text, confidence, psm_mode_used)
    - _Bug_Condition: isBugCondition(input) where input.psmModeMismatch = true_
    - _Expected_Behavior: System tests both PSM modes, selects best result_
    - _Preservation: PSM comparison does not affect labels where PSM 3 works correctly_
    - _Requirements: 1.1, 1.2, 2.6_

  - [x] 5.4 Implement fallback mechanism
    - Update `extract_text()` to call `_extract_with_psm_comparison()`
    - After extraction, call `_is_garbage_text()` to check result
    - If garbage detected AND lang != 'eng':
      - Log warning about garbage output
      - Retry extraction with `lang='eng'` only
      - Call `_extract_with_psm_comparison()` again with 'eng'
      - Check if fallback result is also garbage
      - If fallback succeeds, log success and return result
      - If fallback also fails, return empty string with error
    - _Bug_Condition: isBugCondition(input) where multilingual extraction produces garbage_
    - _Expected_Behavior: System detects garbage, retries with lang='eng', returns valid result or clear error_
    - _Preservation: Fallback does not affect successful extractions_
    - _Requirements: 2.2, 2.5_

  - [x] 5.5 Add detailed diagnostic logging
    - Log Tesseract command being executed (lang, config, PSM mode)
    - Log image dimensions and quality metrics (mean intensity)
    - Log confidence scores for each extraction attempt
    - Log PSM comparison results (which mode selected, why)
    - Log garbage detection results (if triggered)
    - Log fallback attempts (if triggered)
    - Use appropriate log levels (INFO for normal, WARNING for issues, ERROR for failures)
    - _Requirements: 1.4, 2.3_

  - [ ] 5.6 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - PSM Comparison Produces Readable Text
    - **IMPORTANT**: Re-run the SAME test from task 1 - do NOT write a new test
    - The test from task 1 encodes the expected behavior
    - When this test passes, it confirms the expected behavior is satisfied
    - Run bug condition exploration test from step 1
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - Verify:
      - PSM comparison selects appropriate mode
      - Garbage detection works correctly
      - Fallback mechanism triggers when needed
      - Debug images are saved
      - Diagnostic logging is detailed
    - _Requirements: 2.1, 2.6_

  - [ ] 5.7 Verify preservation tests still pass
    - **Property 2: Preservation** - Valid OCR Input Behavior
    - **IMPORTANT**: Re-run the SAME tests from task 2 - do NOT write new tests
    - Run preservation property tests from step 2
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Verify:
      - Single-column English labels still extract correctly
      - Text similarity calculation still accurate
      - Template creation workflow still works
      - Performance remains acceptable (< 400ms target, may be ~500-600ms with PSM comparison)
    - _Requirements: 3.1, 3.2, 3.3, 3.4_

---

## Phase 4: Integration & Validation

- [ ] 6. Integration testing with real Decathlon labels
  - Test full OCR workflow with actual problematic labels
  - Verify PSM comparison selects correct mode
  - Verify garbage detection works on real garbage output
  - Verify fallback mechanism triggers appropriately
  - Verify debug images saved correctly
  - Verify diagnostic logging provides useful information
  - Test edge cases:
    - All language packs missing (should fallback to 'eng')
    - Blank/corrupted images (should return clear error)
    - Mixed quality labels (should handle gracefully)
  - Document results and any remaining issues

- [ ] 7. Performance validation
  - Measure OCR processing time with PSM comparison
  - Target: < 600ms per image (allows ~200ms overhead for comparison)
  - If performance unacceptable, consider:
    - Caching PSM mode selection per template
    - Only comparing PSM modes when confidence is low
    - Parallel PSM testing (if possible)
  - Document performance metrics

- [ ] 8. Checkpoint - Ensure all tests pass
  - Run all exploration tests (should now pass)
  - Run all preservation tests (should still pass)
  - Run integration tests (should pass)
  - Verify no regressions in existing functionality
  - Ask user to test with real Decathlon labels
  - Document any remaining issues or questions

---

## Notes

**Testing Methodology:**
- Exploration tests (Task 1) MUST FAIL on unfixed code - this confirms the bug exists
- Preservation tests (Task 2) MUST PASS on unfixed code - this confirms baseline behavior
- After fix, exploration tests MUST PASS - this confirms the bug is fixed
- After fix, preservation tests MUST STILL PASS - this confirms no regressions

**Priority Order:**
1. Debug image saving (Task 3) - User needs to inspect images immediately
2. Garbage detection (Task 4) - Core defensive mechanism
3. PSM comparison (Task 5.3) - Likely root cause based on user context
4. Fallback mechanism (Task 5.4) - Safety net for edge cases
5. Language validation (Task 5.1) - Less critical since all packs installed

**User Context:**
- All 161 language packs installed, so language validation is defensive but not urgent
- Root cause likely PSM mode mismatch or image preprocessing
- User needs debug images to inspect preprocessing quality
- Focus on PSM comparison and garbage detection first

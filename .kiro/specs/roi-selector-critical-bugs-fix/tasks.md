# Implementation Plan

## Overview

This implementation plan addresses 3 critical bugs in the Template Management Dialog:
1. **Bug 1 (HIGHEST)**: Canvas Widget Lifecycle Error - ValueError when canvas.winfo_exists() returns False
2. **Bug 2 (HIGH)**: ROI State Conflict / Overlap Drawing - ROI callback not triggered immediately
3. **Bug 3 (MEDIUM)**: OCR Incomplete Text Extraction - Multi-language support needed

**Implementation Order**: Exploration tests → Preservation tests → Bug fixes → Verification

---

## Phase 1: Exploration Tests (BEFORE Fix)

### Bug 1: Canvas Widget Lifecycle Error

- [ ] 1. Write bug condition exploration test for Canvas Lifecycle Error
  - **Property 1: Bug Condition** - Canvas Validation Before Binding
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: Scope the property to concrete failing cases: canvas where winfo_exists() returns False
  - Test that ROISelector.__init__(invalid_canvas, image, callback) raises ValueError with clear message
  - Test scenarios:
    - Canvas where winfo_exists() returns False
    - Canvas destroyed before ROISelector creation
    - Canvas not fully rendered (timing issue)
  - Run test on UNFIXED code
  - **EXPECTED OUTCOME**: Test FAILS with ValueError or TclError (this is correct - it proves the bug exists)
  - Document counterexamples found (e.g., "ROISelector(invalid_canvas) crashes with ValueError instead of raising clear error")
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.1, 1.2, 1.3_

### Bug 2: ROI State Conflict / Overlap Drawing

- [ ] 2. Write bug condition exploration test for ROI State Conflict
  - **Property 1: Bug Condition** - Proper State Cleanup Between Selections
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: Scope the property to concrete failing cases: sequential ROISelector creation without cleanup
  - Test that creating new ROISelector without unbind() causes:
    - Callback not triggered immediately after mouse up
    - Multiple rectangles drawn simultaneously (overlap)
    - Previous ROI appears when switching buttons
  - Test scenarios:
    - Create ROISelector for Recto → Create ROISelector for Verso (no cleanup)
    - Verify callback timing
    - Verify no overlap drawing
  - Run test on UNFIXED code
  - **EXPECTED OUTCOME**: Test FAILS with callback timing issues or overlap (this is correct - it proves the bug exists)
  - Document counterexamples found (e.g., "Sequential ROISelector creation causes overlap instead of clean state")
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.1, 1.2, 1.3, 1.4_

### Bug 3: OCR Incomplete Text Extraction

- [ ] 3. Write bug condition exploration test for OCR Incomplete Text Extraction
  - **Property 1: Bug Condition** - Complete Multi-Line Text Extraction
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: Scope the property to concrete failing cases: multi-line text and CJK characters
  - Test that OCR with --psm 7 on multi-line text extracts incomplete text:
    - Multi-line English: "MADE IN\nVIETNAM" → Should extract both lines
    - Chinese text: "中国制造\n100%棉" → Should extract all characters
    - Russian text: "СДЕЛАНО В\nРОССИИ" → Should extract all Cyrillic characters
  - Verify character coverage >= 95%
  - Run test on UNFIXED code with current config.json (--psm 7, lang=eng)
  - **EXPECTED OUTCOME**: Test FAILS with incomplete text extraction (this is correct - it proves the bug exists)
  - Document counterexamples found (e.g., "Multi-line text 'MADE IN\nVIETNAM' extracts only 'MADE IN' (missing 'VIETNAM')")
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.1, 1.2, 1.3_

---

## Phase 2: Preservation Tests (BEFORE Fix)

- [ ] 4. Write preservation property tests for all 3 bugs (BEFORE implementing fix)
  - **Property 2: Preservation** - Existing Functionality Preserved
  - **IMPORTANT**: Follow observation-first methodology
  - Observe behavior on UNFIXED code for non-buggy inputs
  - Write property-based tests capturing observed behavior patterns from Preservation Requirements
  - Property-based testing generates many test cases for stronger guarantees
  
  **Bug 1 Preservation Tests**:
  - Observe: ROISelector with valid canvas (winfo_exists() = True) binds events successfully
  - Observe: Mouse drag on valid canvas draws rectangles correctly
  - Observe: Callback receives correct ROI coordinates with display scale adjustment
  - Write property-based test: for all valid canvas states, ROISelector works correctly
  
  **Bug 2 Preservation Tests**:
  - Observe: Single ROISelector instance (no switching) works without issues
  - Observe: ROI coordinate calculation with display scale adjustment is accurate
  - Observe: Minimum ROI size validation (>10x10 pixels) works correctly
  - Write property-based test: for all single ROI selections, behavior is correct
  
  **Bug 3 Preservation Tests**:
  - Observe: Single-line English text extracts with high accuracy using --psm 7
  - Observe: OCR processing completes within 400ms
  - Observe: Text similarity calculation uses normalized Levenshtein distance
  - Observe: Preprocessing produces binary images suitable for OCR
  - Write property-based test: for all single-line English text, accuracy is preserved
  
  - Run tests on UNFIXED code
  - **EXPECTED OUTCOME**: Tests PASS (this confirms baseline behavior to preserve)
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3 (Bug 1), 3.1, 3.2, 3.3 (Bug 2), 3.1, 3.2, 3.3, 3.4 (Bug 3)_

---

## Phase 3: Implementation

### Bug 1: Canvas Widget Lifecycle Error

- [ ] 5. Fix Canvas Widget Lifecycle Error

  - [ ] 5.1 Add canvas validation in ROISelector.__init__()
    - File: `src/presentation_layer/template_dialog.py`
    - Before line 67 (first canvas.bind() call), add canvas.winfo_exists() check
    - Raise ValueError with clear message if canvas is invalid: "Canvas widget is invalid or destroyed. Cannot create ROISelector."
    - Wrap canvas.bind() calls (lines 67-72) in try-except block
    - Catch exceptions and raise ValueError with meaningful message
    - Add logger.error() calls for debugging
    - _Bug_Condition: isBugCondition_CanvasLifecycle(input) where input.canvas.winfo_exists() = False_
    - _Expected_Behavior: Raise clear ValueError without crashing_
    - _Preservation: Valid canvas continues to bind events successfully_
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 3.1, 3.2, 3.3_

  - [ ] 5.2 Add canvas validation in button handlers
    - File: `src/presentation_layer/template_dialog.py`
    - In `_on_select_recto_roi()`, `_on_select_verso_roi()`, `_on_select_washing_roi()` methods
    - Before creating ROISelector, check canvas.winfo_exists()
    - Show error messagebox if canvas is invalid: "Canvas is not available. Please try uploading the image again."
    - Return early to prevent ROISelector creation
    - _Bug_Condition: Canvas invalid when button clicked_
    - _Expected_Behavior: Show user-friendly error message_
    - _Preservation: Valid canvas continues to work_
    - _Requirements: 2.1, 2.2, 2.3_

  - [ ] 5.3 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - Canvas Validation Before Binding
    - **IMPORTANT**: Re-run the SAME test from task 1 - do NOT write a new test
    - The test from task 1 encodes the expected behavior
    - When this test passes, it confirms the expected behavior is satisfied
    - Run bug condition exploration test from step 1
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - Verify ValueError raised with clear message for invalid canvas
    - Verify no crashes occur
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

  - [ ] 5.4 Verify preservation tests still pass
    - **Property 2: Preservation** - Valid Canvas Continues to Work
    - **IMPORTANT**: Re-run the SAME tests from task 4 (Bug 1 section) - do NOT write new tests
    - Run preservation property tests from step 4
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Confirm valid canvas binds events successfully
    - Confirm mouse drag draws rectangles correctly
    - Confirm callback receives correct ROI coordinates
    - _Requirements: 3.1, 3.2, 3.3_

### Bug 2: ROI State Conflict / Overlap Drawing

- [ ] 6. Fix ROI State Conflict / Overlap Drawing

  - [ ] 6.1 Implement unbind() method in ROISelector class
    - File: `src/presentation_layer/template_dialog.py`
    - Add new method after line 115 (end of ROISelector class)
    - Unbind all three mouse events: <ButtonPress-1>, <B1-Motion>, <ButtonRelease-1>
    - Handle case where canvas may already be destroyed (try-except with winfo_exists() check)
    - Add logger.debug() for error cases
    - Implementation:
      ```python
      def unbind(self):
          """
          Cleanup method to unbind canvas events
          
          Unbinds all mouse events from the canvas. This should be called
          before creating a new ROISelector instance to prevent overlapping bindings.
          """
          try:
              if self.canvas.winfo_exists():
                  self.canvas.unbind("<ButtonPress-1>")
                  self.canvas.unbind("<B1-Motion>")
                  self.canvas.unbind("<ButtonRelease-1>")
          except Exception as e:
              # Canvas may already be destroyed, ignore errors
              logger.debug(f"Error unbinding canvas events: {e}")
      ```
    - _Bug_Condition: isBugCondition_ROIStateConflict(input) where previous_selector_exists AND NOT previous_selector_unbound_
    - _Expected_Behavior: All canvas bindings removed cleanly_
    - _Preservation: Single ROISelector continues to work_
    - _Requirements: 2.2, 2.3, 2.4, 3.1, 3.2, 3.3_

  - [ ] 6.2 Call unbind() before creating new ROISelector
    - File: `src/presentation_layer/template_dialog.py`
    - In `_on_select_recto_roi()`, `_on_select_verso_roi()`, `_on_select_washing_roi()` methods
    - Before creating new ROISelector instance, check if previous selector exists
    - Call unbind() on previous selector
    - Store new ROISelector instance as `self.roi_selector`
    - Implementation:
      ```python
      # Clean up previous ROISelector before creating new one
      if hasattr(self, 'roi_selector') and self.roi_selector is not None:
          self.roi_selector.unbind()
      ```
    - _Bug_Condition: Sequential ROISelector creation_
    - _Expected_Behavior: Previous bindings removed before new creation_
    - _Preservation: Single selection continues to work_
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

  - [ ] 6.3 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - Proper State Cleanup Between Selections
    - **IMPORTANT**: Re-run the SAME test from task 2 - do NOT write a new test
    - The test from task 2 encodes the expected behavior
    - When this test passes, it confirms the expected behavior is satisfied
    - Run bug condition exploration test from step 2
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - Verify callback triggers immediately after mouse up
    - Verify no overlap drawing occurs
    - Verify clean state between selections
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

  - [ ] 6.4 Verify preservation tests still pass
    - **Property 2: Preservation** - Single ROISelector Continues to Work
    - **IMPORTANT**: Re-run the SAME tests from task 4 (Bug 2 section) - do NOT write new tests
    - Run preservation property tests from step 4
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Confirm single ROISelector works without issues
    - Confirm ROI coordinate calculation is accurate
    - Confirm minimum size validation works
    - _Requirements: 3.1, 3.2, 3.3_

### Bug 3: OCR Incomplete Text Extraction

- [ ] 7. Fix OCR Incomplete Text Extraction

  - [ ] 7.1 Update Tesseract configuration in config.json
    - File: `config/config.json`
    - Line 28: Change from "--psm 7 --oem 3" to "--psm 6 --oem 3"
      - --psm 6 = Assume uniform block of text (better for multi-line)
      - Alternative: "--psm 3 --oem 3" for automatic page segmentation
    - Line 27: Change from "lang": "eng" to "lang": "eng+chi_sim+rus+ell"
      - Supports English, Simplified Chinese, Russian, Greek
      - Requires Tesseract language packs installed
    - _Bug_Condition: isBugCondition_OCRIncomplete(input) where text_is_multiline OR contains_cjk_characters_
    - _Expected_Behavior: Complete text extraction with 95%+ character coverage_
    - _Preservation: Single-line English text continues to work with high accuracy_
    - _Requirements: 2.1, 2.2, 3.1, 3.2, 3.3, 3.4_

  - [ ] 7.2 Update PaddleOCR configuration in config.json
    - File: `config/config.json`
    - Line 31: Change from "lang": "en" to "lang": "ch" for better CJK support
      - Or use "lang": "chinese_cht_en" for traditional Chinese + English
    - Optional: Line 37: Consider increasing gaussian_kernel_size to [5, 5] for better noise reduction
    - Optional: Line 39: Consider adjusting clahe_clip_limit to 3.0 for better contrast
    - _Bug_Condition: CJK text extraction_
    - _Expected_Behavior: PaddleOCR handles CJK text correctly_
    - _Preservation: Preprocessing quality maintained_
    - _Requirements: 2.2, 2.3, 3.4_

  - [ ] 7.3 Add CJK detection logic to simple_ocr.py
    - File: `src/processing_layer/simple_ocr.py`
    - Add new method `_contains_cjk(text: str) -> bool` to detect CJK characters
    - Implementation:
      ```python
      def _contains_cjk(self, text: str) -> bool:
          """Check if text contains CJK characters"""
          for char in text:
              if '\u4e00' <= char <= '\u9fff':  # Chinese
                  return True
              if '\u3040' <= char <= '\u309f':  # Hiragana
                  return True
              if '\u30a0' <= char <= '\u30ff':  # Katakana
                  return True
              if '\uac00' <= char <= '\ud7af':  # Korean
                  return True
          return False
      ```
    - _Bug_Condition: CJK character detection needed_
    - _Expected_Behavior: Accurate CJK detection_
    - _Preservation: No impact on existing functionality_
    - _Requirements: 2.2, 2.3_

  - [ ] 7.4 Add engine selection logic to template_manager.py
    - File: `src/application_layer/template_manager.py`
    - Add method `_select_ocr_engine(image: np.ndarray) -> OCREngine`
    - Quick Tesseract scan to detect language
    - If CJK detected, use PaddleOCR; otherwise use Tesseract
    - Implementation:
      ```python
      def _select_ocr_engine(self, image: np.ndarray) -> OCREngine:
          """Select appropriate OCR engine based on image content"""
          # Quick Tesseract scan to detect language
          quick_result = self.tesseract_engine.extract_text(image)
          
          if self._contains_cjk(quick_result.full_text):
              # Use PaddleOCR for CJK text
              return self.paddle_engine
          else:
              # Use Tesseract for Latin text
              return self.tesseract_engine
      ```
    - Update `_extract_text_tesseract()` method to use engine selection
    - _Bug_Condition: Engine selection based on content_
    - _Expected_Behavior: PaddleOCR prioritized for CJK text_
    - _Preservation: Tesseract continues to work for Latin text_
    - _Requirements: 2.2, 2.3, 3.1, 3.2_

  - [ ] 7.5 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - Complete Multi-Line Text Extraction
    - **IMPORTANT**: Re-run the SAME test from task 3 - do NOT write a new test
    - The test from task 3 encodes the expected behavior
    - When this test passes, it confirms the expected behavior is satisfied
    - Run bug condition exploration test from step 3
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - Verify multi-line text extracts completely (95%+ character coverage)
    - Verify CJK text extracts correctly
    - Verify processing time < 400ms
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

  - [ ] 7.6 Verify preservation tests still pass
    - **Property 2: Preservation** - Single-Line OCR Continues to Work
    - **IMPORTANT**: Re-run the SAME tests from task 4 (Bug 3 section) - do NOT write new tests
    - Run preservation property tests from step 4
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Confirm single-line English text accuracy preserved
    - Confirm OCR processing time < 400ms
    - Confirm text similarity calculation unchanged
    - Confirm preprocessing quality maintained
    - _Requirements: 3.1, 3.2, 3.3, 3.4_

---

## Phase 4: Final Verification

- [ ] 8. Checkpoint - Ensure all tests pass
  - Run all exploration tests (tasks 1, 2, 3) - should now PASS
  - Run all preservation tests (task 4) - should still PASS
  - Run full test suite to verify no regressions
  - Test full template creation workflow:
    - Upload image with multi-line label
    - Select Recto ROI (verify no crash, immediate callback)
    - Select Verso ROI (verify no overlap, clean state)
    - Verify OCR extracts complete text
    - Save template to database
  - Test with foreign language labels:
    - Chinese label: "中国制造\n100%棉"
    - Russian label: "СДЕЛАНО В\nРОССИИ"
    - Greek label: "ΚΑΤΑΣΚΕΥΗ\nΕΛΛΑΔΑ"
  - Verify all 3 bugs are fixed
  - Ask user if questions arise or if additional testing is needed

---

## Notes

**Testing Methodology**:
- **Exploration Tests (Tasks 1-3)**: Write BEFORE fix, expect FAILURE on unfixed code
- **Preservation Tests (Task 4)**: Write BEFORE fix, expect PASS on unfixed code
- **Verification (Tasks 5.3-7.6)**: Re-run SAME tests after fix, expect PASS

**Property-Based Testing**:
- Recommended for preservation tests to generate many test cases automatically
- Provides stronger guarantees that behavior is unchanged for all non-buggy inputs
- Use Hypothesis library for Python property-based testing

**Multi-Language Support**:
- Requires Tesseract language packs: `sudo apt-get install tesseract-ocr-chi-sim tesseract-ocr-rus tesseract-ocr-ell`
- PaddleOCR automatically downloads language models on first use
- Test with real label images containing Chinese, Russian, Greek text

**Performance Target**:
- OCR processing time must remain < 400ms per image
- Monitor performance with multi-language config to ensure no degradation

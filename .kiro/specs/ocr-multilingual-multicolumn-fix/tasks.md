# Implementation Plan

## Overview
This task list implements the OCR multilingual multi-column bugfix using the bug condition methodology. The fix involves three key changes:
1. Change Tesseract PSM from `--psm 6` to `--psm 3` for multi-column detection
2. Remove hardcoded `lang='eng'` and use configured language from config.json
3. Add automatic PaddleOCR fallback for CJK languages (Russian/Chinese)

## Task Execution Order
1. **Exploration Test** (Task 1) - Write BEFORE fix to surface counterexamples
2. **Preservation Test** (Task 2) - Write BEFORE fix to capture baseline behavior
3. **Implementation** (Task 3) - Apply the fix with sub-tasks for verification
4. **Checkpoint** (Task 4) - Final validation

---

- [ ] 1. Write bug condition exploration test
  - **Property 1: Bug Condition** - Multi-column and Multilingual Text Extraction
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: For deterministic bugs, scope the property to the concrete failing case(s) to ensure reproducibility
  - Test implementation details from Bug Condition in design:
    - Create test label with 2-column English text layout
    - Create test label with Chinese characters "洗涤说明"
    - Create test label with Russian Cyrillic text
    - Create test label with 3 columns and mixed English/Chinese
  - The test assertions should match the Expected Behavior Properties from design:
    - `result.containsAllColumns = true`
    - `result.containsAllLanguages = true`
    - `result.textCompleteness > 0.9`
  - Run test on UNFIXED code (current PSM 6, hardcoded lang='eng')
  - **EXPECTED OUTCOME**: Test FAILS (this is correct - it proves the bug exists)
  - Document counterexamples found to understand root cause:
    - Multi-column text extraction returns only first line or column
    - CJK characters return empty string or garbled text
    - Configured multilingual support is ignored by template_manager
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4_

- [ ] 2. Write preservation property tests (BEFORE implementing fix)
  - **Property 2: Preservation** - Single-column English Label Behavior
  - **IMPORTANT**: Follow observation-first methodology
  - Observe behavior on UNFIXED code for non-buggy inputs:
    - Single-column English labels extract correctly
    - Text similarity calculation (Levenshtein distance) works correctly
    - Template creation workflow works correctly
    - OCR performance is < 400ms
  - Write property-based tests capturing observed behavior patterns from Preservation Requirements:
    - For all single-column English labels, text extraction remains unchanged
    - For all text similarity calculations, Levenshtein distance remains accurate
    - For all template creation workflows, process remains unchanged
    - For all OCR operations, performance remains < 400ms
  - Property-based testing generates many test cases for stronger guarantees
  - Run tests on UNFIXED code
  - **EXPECTED OUTCOME**: Tests PASS (this confirms baseline behavior to preserve)
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3, 3.4_

- [x] 3. Fix for OCR multilingual multi-column bug

  - [x] 3.1 Fix simple_ocr.py - Change default PSM and add CJK detection
    - **File**: `src/processing_layer/simple_ocr.py`
    - **Class**: `TesseractOCR`
    - **Line 127**: Change `__init__` method default config parameter
      - Current: `config: str = '--psm 6'`
      - Fixed: `config: str = '--psm 3 --oem 3'`
      - Rationale: PSM 3 enables automatic page segmentation with OSD (Orientation and Script Detection) for multi-column layouts
    - **After line 131**: Add CJK detection helper method
      ```python
      def _contains_cjk_languages(self, lang: str) -> bool:
          """
          Check if language string contains CJK languages
          
          Args:
              lang: Language code string (e.g., 'eng+chi_sim+rus+ell')
              
          Returns:
              True if CJK languages detected
          """
          cjk_codes = ['chi_sim', 'chi_tra', 'jpn', 'kor', 'rus', 'ell']
          return any(code in lang for code in cjk_codes)
      ```
    - _Bug_Condition: isBugCondition(input) where input.hasMultiColumnLayout = true OR input.containsCJKLanguages = true_
    - _Expected_Behavior: For all inputs where isBugCondition(input), extractText'(input) SHALL extract complete text from all columns and all languages with textCompleteness > 0.9_
    - _Preservation: For all inputs where NOT isBugCondition(input), extractText'(input) = extractText(input)_
    - _Requirements: 1.1, 1.2, 2.1, 2.2, 3.1, 3.2_

  - [x] 3.2 Fix template_manager.py - Add configuration dependency and engine selection
    - **File**: `src/application_layer/template_manager.py`
    - **Class**: `TemplateManager`
    - **Step 1**: Import ConfigurationManager at top of file (after line 18)
      ```python
      from .configuration_manager import ConfigurationManager
      ```
    - **Step 2**: Modify `__init__` method (line 138) to accept ConfigurationManager
      - Add parameter: `config_manager: Optional[ConfigurationManager] = None`
      - Add after line 147: `self.config_manager = config_manager`
    - **Step 3**: Add engine selection method (after line 151)
      ```python
      def _select_ocr_engine(self):
          """
          Select appropriate OCR engine based on configured languages
          
          Returns:
              OCREngine instance (TesseractOCR or PaddleOCR)
          """
          from ..processing_layer.simple_ocr import TesseractOCR, PaddleOCR
          
          # Default to Tesseract if no config
          if not self.config_manager:
              return TesseractOCR()
          
          # Get language configuration
          lang = self.config_manager.config.ocr.tesseract.lang
          config = self.config_manager.config.ocr.tesseract.config
          
          # Check if CJK languages are present
          cjk_codes = ['chi_sim', 'chi_tra', 'jpn', 'kor', 'rus', 'ell']
          has_cjk = any(code in lang for code in cjk_codes)
          
          if has_cjk:
              # Use PaddleOCR for CJK languages
              paddle_lang = self.config_manager.config.ocr.paddleocr.lang
              use_gpu = self.config_manager.config.ocr.paddleocr.use_gpu
              return PaddleOCR(lang=paddle_lang, use_gpu=use_gpu)
          else:
              # Use Tesseract for non-CJK languages
              return TesseractOCR(lang=lang, config=config)
      ```
    - **Step 4**: Replace `_extract_text_tesseract` method (line 318) with new `_extract_text_ocr`
      - Rename method from `_extract_text_tesseract` to `_extract_text_ocr`
      - Replace implementation to use OCR engine selection:
      ```python
      def _extract_text_ocr(self, image: np.ndarray) -> str:
          """
          Extract text from image using appropriate OCR engine
          
          Args:
              image: Input image
              
          Returns:
              Extracted text
          """
          try:
              # Select appropriate OCR engine
              engine = self._select_ocr_engine()
              
              # Extract text using selected engine
              result = engine.extract_text(image)
              
              if result.success:
                  return result.full_text.strip()
              else:
                  logger.error(f"OCR extraction failed: {result.error_message}")
                  return ""
                  
          except Exception as e:
              logger.error(f"OCR extraction failed: {e}")
              return ""
      ```
    - **Step 5**: Update method calls in `create_from_image` (lines 234, 235)
      - Change `self._extract_text_tesseract(recto_image)` to `self._extract_text_ocr(recto_image)`
      - Change `self._extract_text_tesseract(verso_image)` to `self._extract_text_ocr(verso_image)`
    - _Bug_Condition: isBugCondition(input) where input.containsCJKLanguages = true OR input.configuredLanguages != 'eng'_
    - _Expected_Behavior: For all inputs where isBugCondition(input), template_manager SHALL use configured language parameter and automatically switch to PaddleOCR for CJK languages_
    - _Preservation: For all inputs where NOT isBugCondition(input), template_manager SHALL continue to use Tesseract with same behavior_
    - _Requirements: 1.4, 2.2, 2.4, 3.2, 3.3_

  - [x] 3.3 Fix template_manager.py - Update factory function
    - **File**: `src/application_layer/template_manager.py`
    - **Function**: `create_template_manager` (line 485)
    - **Step 1**: Import ConfigurationManager at top of file (if not already done in 3.2)
    - **Step 2**: Modify factory function to load and pass configuration
      ```python
      def create_template_manager(
          db_path: str = "data/database/inspection.db",
          templates_dir: str = "templates",
          config_path: str = "config/config.json"
      ) -> TemplateManager:
          """
          Convenience function to create TemplateManager with configuration
          
          Args:
              db_path: Database path
              templates_dir: Templates directory
              config_path: Configuration file path
              
          Returns:
              TemplateManager instance
          """
          db = DatabaseManager(db_path)
          config_manager = ConfigurationManager(config_path)
          return TemplateManager(db, templates_dir, config_manager)
      ```
    - _Bug_Condition: isBugCondition(input) where template_manager is created without configuration_
    - _Expected_Behavior: Factory function SHALL load configuration and pass to TemplateManager_
    - _Preservation: Existing template_manager creation workflow SHALL remain unchanged_
    - _Requirements: 2.4, 3.3_

  - [x] 3.4 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - Multi-column and Multilingual Text Extraction
    - **IMPORTANT**: Re-run the SAME test from task 1 - do NOT write a new test
    - The test from task 1 encodes the expected behavior
    - When this test passes, it confirms the expected behavior is satisfied
    - Run bug condition exploration test from step 1
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - Verify all test cases pass:
      - Multi-column text extraction returns all columns
      - CJK characters are extracted correctly
      - Configured multilingual support is used
      - PaddleOCR is automatically selected for CJK languages
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

  - [x] 3.5 Verify preservation tests still pass
    - **Property 2: Preservation** - Single-column English Label Behavior
    - **IMPORTANT**: Re-run the SAME tests from task 2 - do NOT write new tests
    - Run preservation property tests from step 2
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Confirm all tests still pass after fix:
      - Single-column English labels extract correctly
      - Text similarity calculation remains accurate
      - Template creation workflow remains unchanged
      - OCR performance remains < 400ms
    - _Requirements: 3.1, 3.2, 3.3, 3.4_

- [ ] 4. Checkpoint - Ensure all tests pass
  - Run complete test suite to verify fix
  - Verify no regressions in existing functionality
  - Verify performance remains within acceptable limits (< 400ms)
  - If any issues arise, ask the user for guidance
  - Document any edge cases or limitations discovered during testing

---

## Notes

### Bug Condition Methodology
This implementation follows the bug condition methodology:
- **C(X)**: Bug Condition - `isBugCondition(input)` where input has multi-column layout OR CJK languages
- **P(result)**: Property - Complete text extraction from all columns and languages
- **¬C(X)**: Non-buggy inputs - Single-column English labels that should be preserved
- **F**: Original function - Tesseract with PSM 6 and hardcoded lang='eng'
- **F'**: Fixed function - Tesseract with PSM 3 and configured language with PaddleOCR fallback

### Testing Strategy
1. **Exploration Test (Task 1)**: Write BEFORE fix to surface counterexamples on unfixed code
2. **Preservation Test (Task 2)**: Write BEFORE fix to capture baseline behavior on unfixed code
3. **Implementation (Task 3)**: Apply fix and verify both exploration and preservation tests pass
4. **Checkpoint (Task 4)**: Final validation of complete fix

### Performance Considerations
- Target OCR performance: < 400ms per image
- PSM 3 may be slightly slower than PSM 6, but provides correct multi-column extraction
- PaddleOCR for CJK languages may require more memory but provides better accuracy
- Monitor performance during testing and optimize if needed

### Configuration Requirements
- `config.json` must have OCR configuration with language settings
- Default language: `eng+chi_sim+rus+ell` for multilingual support
- PaddleOCR configuration: `lang: "ch"`, `use_gpu: false`
- Tesseract configuration: `config: "--psm 3 --oem 3"`

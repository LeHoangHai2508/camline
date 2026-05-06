# OCR Multilingual Multi-Column Bugfix Design

## Overview

This design addresses critical OCR failures when processing Decathlon labels with multi-column layouts and multilingual text (English, Chinese, Russian, Greek). The fix involves three key changes:

1. **Multi-column Layout Handling**: Change Tesseract PSM mode from `--psm 6` (uniform block) to `--psm 3` (automatic page segmentation) to correctly detect and extract text from multi-column layouts
2. **Dynamic Language Configuration**: Remove hardcoded `lang='eng'` in `template_manager.py` and dynamically load language configuration from `config.json`
3. **CJK Language Detection**: Implement automatic engine switching to PaddleOCR when CJK languages (Chinese, Russian, Greek) are detected in the configuration

The fix is minimal and targeted, preserving existing behavior for single-column English labels while enabling correct extraction for complex multilingual layouts.

## Glossary

- **Bug_Condition (C)**: The condition that triggers the bug - when labels have multi-column layout OR contain CJK languages
- **Property (P)**: The desired behavior - complete text extraction from all columns and all configured languages
- **Preservation**: Existing single-column English label extraction that must remain unchanged by the fix
- **PSM (Page Segmentation Mode)**: Tesseract configuration that controls how the engine segments the page layout
  - `--psm 6`: Assumes uniform block of text (current, causes bug)
  - `--psm 3`: Automatic page segmentation with OSD (fixed version)
- **CJK Languages**: Chinese, Japanese, Korean character sets (chi_sim, chi_tra, jpn, kor in Tesseract)
- **TesseractOCR**: OCR engine class in `simple_ocr.py` that wraps pytesseract
- **TemplateManager**: Class in `template_manager.py` that creates templates and extracts OCR text
- **ConfigurationManager**: Class that loads and manages `config.json` settings

## Bug Details

### Bug Condition

The bug manifests when the OCR engine processes labels with multi-column layouts or multilingual text. The `TesseractOCR` class uses `--psm 6` (uniform block of text) which cannot handle multi-column layouts, and `template_manager._extract_text_tesseract()` uses hardcoded `lang='eng'` which ignores configured multilingual support.

**Formal Specification:**
```
FUNCTION isBugCondition(input)
  INPUT: input of type LabelImage
  OUTPUT: boolean
  
  RETURN input.hasMultiColumnLayout = true
         OR input.containsCJKLanguages = true
         OR (input.configuredLanguages != 'eng' AND input.actualLanguage != 'eng')
END FUNCTION
```

### Examples

- **Multi-column Decathlon label**: Label with 2-column text layout → Tesseract with `--psm 6` extracts only first line
- **Chinese text label**: Label with "洗涤说明" → Hardcoded `lang='eng'` fails to extract Chinese characters
- **Russian text label**: Label with Cyrillic text, config has `lang="eng+chi_sim+rus+ell"` → `template_manager` ignores config and uses `lang='eng'`
- **Edge case - Mixed layout**: Label with 3 columns and mixed English/Chinese → Both PSM and language issues cause incomplete extraction

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- Single-column English labels must continue to extract correctly with same accuracy
- Text similarity calculation (Levenshtein distance) must remain unchanged
- Template creation workflow must remain unchanged for simple labels
- OCR performance must remain within acceptable limits (< 400ms target)

**Scope:**
All inputs that do NOT involve multi-column layouts or CJK languages should be completely unaffected by this fix. This includes:
- Single-column English labels with simple layout
- Labels processed with default Tesseract configuration
- Existing template database entries

## Hypothesized Root Cause

Based on the bug description and code analysis, the root causes are:

1. **Incorrect PSM Configuration**: The `TesseractOCR` class defaults to `--psm 6` (uniform block of text)
   - This mode assumes single-column layout
   - Multi-column text is read incorrectly (only first line or column)
   - Solution: Change default to `--psm 3` (automatic page segmentation)

2. **Hardcoded Language Parameter**: The `template_manager._extract_text_tesseract()` method uses hardcoded `lang='eng'`
   - Line 329: `text = pytesseract.image_to_string(binary, lang='eng')`
   - Ignores configured multilingual support in `config.json`
   - Solution: Load language from configuration and pass to OCR engine

3. **No CJK Engine Switching**: No automatic fallback to PaddleOCR for CJK languages
   - Tesseract has lower accuracy for small CJK characters
   - PaddleOCR is optimized for CJK text extraction
   - Solution: Detect CJK languages in config and use PaddleOCR when present

4. **Configuration Not Propagated**: `template_manager` doesn't receive or use `ConfigurationManager`
   - Cannot access OCR configuration from `config.json`
   - Solution: Pass configuration to `TemplateManager` constructor

## Correctness Properties

Property 1: Bug Condition - Multi-column and Multilingual Text Extraction

_For any_ label image where the bug condition holds (multi-column layout OR CJK languages present), the fixed OCR extraction SHALL extract complete text from all columns and all configured languages with text completeness > 0.9.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4**

Property 2: Preservation - Single-column English Label Behavior

_For any_ label image where the bug condition does NOT hold (single-column English labels), the fixed OCR extraction SHALL produce the same result as the original extraction, preserving existing accuracy and performance.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4**

## Fix Implementation

### Changes Required

Assuming our root cause analysis is correct:

**File 1**: `src/processing_layer/simple_ocr.py`

**Class**: `TesseractOCR`

**Specific Changes**:
1. **Change Default PSM Mode**: Modify `__init__` method default config parameter
   - Current: `config: str = '--psm 6'`
   - Fixed: `config: str = '--psm 3 --oem 3'`
   - Rationale: PSM 3 enables automatic page segmentation with OSD (Orientation and Script Detection)

2. **Add CJK Detection Method**: Add helper method to detect CJK languages
   ```python
   def _contains_cjk_languages(self, lang: str) -> bool:
       """Check if language string contains CJK languages"""
       cjk_codes = ['chi_sim', 'chi_tra', 'jpn', 'kor', 'rus', 'ell']
       return any(code in lang for code in cjk_codes)
   ```

**File 2**: `src/application_layer/template_manager.py`

**Class**: `TemplateManager`

**Specific Changes**:
1. **Add Configuration Dependency**: Modify `__init__` to accept `ConfigurationManager`
   - Add parameter: `config_manager: Optional[ConfigurationManager] = None`
   - Store as instance variable: `self.config_manager = config_manager`

2. **Remove Hardcoded Language**: Modify `_extract_text_tesseract` method
   - Current line 329: `text = pytesseract.image_to_string(binary, lang='eng')`
   - Fixed: Load language from config and use configured value
   ```python
   # Get language from config or default to 'eng'
   lang = 'eng'
   if self.config_manager:
       lang = self.config_manager.config.ocr.tesseract.lang
   
   text = pytesseract.image_to_string(binary, lang=lang)
   ```

3. **Add Engine Selection Logic**: Add method to select OCR engine based on language
   ```python
   def _select_ocr_engine(self) -> OCREngine:
       """Select appropriate OCR engine based on configured languages"""
       if not self.config_manager:
           return TesseractOCR()
       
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

4. **Update `_extract_text_tesseract` to use OCR Engine**: Replace direct pytesseract calls with OCR engine
   - Rename method to `_extract_text_ocr` (more generic)
   - Use `_select_ocr_engine()` to get appropriate engine
   - Call `engine.extract_text(image)` instead of direct pytesseract

**File 3**: `src/application_layer/template_manager.py` (factory function)

**Function**: `create_template_manager`

**Specific Changes**:
1. **Add Configuration Loading**: Load configuration and pass to TemplateManager
   ```python
   def create_template_manager(
       db_path: str = "data/database/inspection.db",
       templates_dir: str = "templates",
       config_path: str = "config/config.json"
   ) -> TemplateManager:
       db = DatabaseManager(db_path)
       config_manager = ConfigurationManager(config_path)
       return TemplateManager(db, templates_dir, config_manager)
   ```

### Architecture Changes

**Component Interaction:**
```
ConfigurationManager (loads config.json)
         ↓
    TemplateManager (receives config)
         ↓
    _select_ocr_engine() (detects CJK)
         ↓
    TesseractOCR (PSM 3, multilang) OR PaddleOCR (CJK optimized)
         ↓
    OCRResult (complete text extraction)
```

**Data Flow:**
1. `config.json` → `ConfigurationManager` loads OCR settings
2. `TemplateManager.__init__` receives `ConfigurationManager` instance
3. `create_from_image()` calls `_extract_text_ocr()` (renamed from `_extract_text_tesseract`)
4. `_extract_text_ocr()` calls `_select_ocr_engine()` to choose engine
5. `_select_ocr_engine()` checks for CJK languages in config
6. If CJK detected → `PaddleOCR`, else → `TesseractOCR` with configured lang
7. OCR engine extracts text with correct configuration
8. Result returned to template creation workflow

## Testing Strategy

### Validation Approach

The testing strategy follows a two-phase approach: first, surface counterexamples that demonstrate the bug on unfixed code, then verify the fix works correctly and preserves existing behavior.

### Exploratory Bug Condition Checking

**Goal**: Surface counterexamples that demonstrate the bug BEFORE implementing the fix. Confirm or refute the root cause analysis. If we refute, we will need to re-hypothesize.

**Test Plan**: Create test labels with multi-column layouts and CJK text. Run OCR extraction on UNFIXED code to observe failures and understand the root cause.

**Test Cases**:
1. **Multi-column Layout Test**: Create label with 2-column English text, extract with `--psm 6` (will fail on unfixed code - extracts only first line)
2. **Chinese Text Test**: Create label with Chinese characters "洗涤说明", extract with hardcoded `lang='eng'` (will fail on unfixed code - returns empty or garbled)
3. **Russian Text Test**: Create label with Cyrillic text, config has `lang="eng+chi_sim+rus+ell"`, but template_manager uses `lang='eng'` (will fail on unfixed code - ignores Russian)
4. **Mixed Layout Test**: Create label with 3 columns and mixed English/Chinese (will fail on unfixed code - both PSM and language issues)

**Expected Counterexamples**:
- Multi-column text extraction returns only first line or column
- CJK characters return empty string or garbled text
- Configured multilingual support is ignored by template_manager
- Possible causes: PSM 6 limitation, hardcoded lang='eng', no CJK detection

### Fix Checking

**Goal**: Verify that for all inputs where the bug condition holds, the fixed function produces the expected behavior.

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition(input) DO
  result := extractText_fixed(input)
  ASSERT (result.containsAllColumns = true) AND
         (result.containsAllLanguages = true) AND
         (result.textCompleteness > 0.9)
END FOR
```

**Test Plan**: After implementing fix, run same test cases and verify complete text extraction.

**Test Cases**:
1. **Multi-column Layout Test**: Verify all columns extracted with PSM 3
2. **Chinese Text Test**: Verify Chinese characters extracted correctly with configured language
3. **Russian Text Test**: Verify Russian text extracted with configured multilingual support
4. **Mixed Layout Test**: Verify all columns and all languages extracted correctly
5. **PaddleOCR Fallback Test**: Verify PaddleOCR is used when CJK languages detected in config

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

**Test Plan**: Observe behavior on UNFIXED code first for single-column English labels, then write property-based tests capturing that behavior.

**Test Cases**:
1. **Single-column English Preservation**: Observe that single-column English labels extract correctly on unfixed code, then write test to verify this continues after fix
2. **Text Similarity Preservation**: Observe that Levenshtein distance calculation works correctly on unfixed code, then write test to verify this continues after fix
3. **Template Creation Preservation**: Observe that template creation workflow works correctly on unfixed code, then write test to verify this continues after fix
4. **Performance Preservation**: Observe that OCR performance is < 400ms on unfixed code, then write test to verify this continues after fix

### Unit Tests

- Test PSM 3 configuration is correctly set in TesseractOCR
- Test language parameter is loaded from config in template_manager
- Test CJK detection logic correctly identifies CJK language codes
- Test engine selection logic chooses PaddleOCR for CJK, Tesseract for non-CJK
- Test edge cases (empty config, missing config, invalid language codes)

### Property-Based Tests

- Generate random single-column English labels and verify extraction remains unchanged
- Generate random multi-column layouts and verify all columns are extracted
- Generate random CJK text and verify correct extraction with appropriate engine
- Test across many language combinations to verify configuration loading

### Integration Tests

- Test full template creation workflow with multi-column Decathlon labels
- Test template creation with multilingual labels (English + Chinese + Russian)
- Test that existing templates continue to work correctly after fix
- Test visual feedback and error handling for OCR failures

# Chinese OCR Character Misrecognition Fix - Design Document

## Overview

The OCR system currently misrecognizes Traditional Chinese characters, producing garbage output like "趱南" instead of "越南" (Vietnam). While Russian Cyrillic recognition works correctly after previous fixes, Chinese text requires specialized preprocessing and recognition parameters to handle the complex stroke patterns of Han characters.

The fix involves three coordinated changes:
1. **Soften preprocessing** for Chinese to preserve stroke integrity (disable sharpening, reduce CLAHE to 1.2)
2. **Enable paragraph mode** in EasyOCR for better multi-character contextual recognition
3. **Implement language-specific filtering** in double-pass merge logic to prevent duplication

**Performance Constraint**: Must maintain or improve processing time from previous optimizations (no regression from ~9-10s double-pass baseline).

## Glossary

- **Bug_Condition (C)**: The condition that triggers the bug - when Traditional Chinese characters are misrecognized as garbage characters due to excessive preprocessing that breaks stroke continuity
- **Property (P)**: The desired behavior - Chinese text like "越南製造" should be recognized correctly with proper stroke integrity and contextual understanding
- **Preservation**: Existing Russian/English recognition behavior that must remain unchanged by the fix
- **preprocess_for_ocr_aggressive**: Current aggressive preprocessing function with 3x upscale, sharpening, and CLAHE 2.0 - needs modification for Chinese
- **Paragraph Mode**: EasyOCR feature (`paragraph=True`) that recognizes multi-character text as unified blocks with contextual understanding
- **Double-Pass OCR**: Strategy where Pass 1 (EasyOCR) extracts CJK+English, Pass 2 (Tesseract) extracts Cyrillic
- **Language-Specific Filtering**: Merge logic that filters Pass 1 for CJK+English only, Pass 2 for Cyrillic only, preventing duplication
- **CJK**: Chinese-Japanese-Korean characters (Unicode range U+4E00 to U+9FFF)
- **Cyrillic**: Russian alphabet (Unicode range U+0400 to U+04FF)
- **Stroke Integrity**: Preservation of smooth, continuous strokes in Chinese characters without fragmentation

## Bug Details

### Bug Condition

The bug manifests when the system processes Traditional Chinese text using `preprocess_for_ocr_aggressive`. The excessive sharpening and high CLAHE clipLimit (2.0) break Chinese character strokes into fragments, causing EasyOCR to misrecognize characters. Additionally, without paragraph mode, characters are recognized in isolation without contextual understanding, further degrading accuracy.

**Formal Specification:**
```
FUNCTION isBugCondition(input)
  INPUT: input of type {image: np.ndarray, language: str}
  OUTPUT: boolean
  
  RETURN input.language IN ['chi_tra', 'ch_tra', 'chi_sim', 'ch_sim']
         AND preprocess_uses_sharpening(input.image)
         AND preprocess_uses_high_clahe(input.image, clipLimit >= 2.0)
         AND easyocr_paragraph_mode_disabled()
         AND OCR_result.contains_garbage_characters()
END FUNCTION
```

### Examples

**Example 1: Traditional Chinese misrecognition**
- Input: Label with "越南" (Vietnam)
- Expected: "越南" recognized correctly
- Actual: "趱南" (garbage character "趱" instead of "越")
- Root Cause: Sharpening breaks the complex strokes of "越" (12 strokes), causing misrecognition

**Example 2: Multi-character Chinese text fragmentation**
- Input: Label with "越南製造" (Made in Vietnam)
- Expected: "越南製造" recognized as unified phrase
- Actual: "趱 南 製 造" (fragmented recognition with garbage)
- Root Cause: Without paragraph mode, each character recognized independently without context

**Example 3: Duplicate text in double-pass merge**
- Input: Label with "越南製造 SIZE"
- Expected: "越南製造 SIZE" (Chinese + English, no duplication)
- Actual: "越南製造 SIZE 越南製造 SIZE" (duplicated because Pass 2 re-extracts Chinese/English)
- Root Cause: Merge logic doesn't filter by language, causing Pass 2 to duplicate Pass 1 results

**Example 4: Edge case - Mixed script label**
- Input: Label with "越南製造 РАЗМЕР" (Chinese + Russian)
- Expected: "越南製造 РАЗМЕР" (clean, no duplication)
- Actual: "越南製造 SIZE РАЗМЕР SIZE" (English duplicated from both passes)
- Root Cause: Both passes extract English, merge doesn't deduplicate by language

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- Russian Cyrillic recognition in Pass 2 (Tesseract) must continue to work correctly with existing preprocessing (2x upscale, standard CLAHE 2.0)
- English text recognition in Pass 1 (EasyOCR) must continue to work correctly alongside Chinese
- Standard `preprocess_for_ocr` (2x upscale) for non-Chinese text must remain unchanged
- Single-pass OCR logic for non-multilingual text must continue to use existing flow
- Confidence score calculation and processing time reporting must remain accurate
- Debug image saving to `temp/debug_ocr/` must continue with appropriate stage labels
- Fast preprocessing mode (`save_debug=False`) must continue to skip debug image saving

**Scope:**
All inputs that do NOT involve Traditional Chinese text should be completely unaffected by this fix. This includes:
- Russian-only labels (single-pass Tesseract)
- English-only labels (single-pass EasyOCR)
- Russian + English labels (double-pass without Chinese)
- Simplified Chinese labels (may benefit from softened preprocessing but not primary target)

## Hypothesized Root Cause

Based on the bug description and codebase analysis, the most likely issues are:

### 1. **Excessive Sharpening Breaks Chinese Strokes**
The `preprocess_for_ocr_aggressive` function applies a sharpening kernel that enhances edges. While beneficial for Latin/Cyrillic scripts, this breaks the smooth, continuous strokes of Chinese characters, causing fragmentation.

**Evidence:**
- File `image_processor.py` line 350-380: Sharpening kernel `[0, -1, 0; -1, 5, -1; 0, -1, 0]` applied after 3x upscale
- Chinese characters have complex stroke patterns (8-20 strokes per character) that require smooth continuity
- Sharpening creates artificial edges that confuse OCR into seeing wrong characters

**Solution:**
- Disable sharpening completely for Chinese preprocessing
- Rely on 3x upscale alone to provide sufficient resolution

### 2. **High CLAHE clipLimit Over-Enhances Chinese Characters**
CLAHE with clipLimit=2.0 creates excessive local contrast enhancement, distorting the subtle stroke thickness variations in Chinese characters.

**Evidence:**
- File `image_processor.py` line 390: `clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))`
- Chinese characters rely on stroke thickness and spacing for differentiation
- Over-enhancement causes strokes to merge or break, changing character appearance

**Solution:**
- Reduce CLAHE clipLimit to 1.2 for gentle contrast enhancement
- Preserve natural stroke thickness variations

### 3. **Missing Paragraph Mode in EasyOCR**
EasyOCR currently processes Chinese text without paragraph mode, causing each character to be recognized independently without contextual understanding.

**Evidence:**
- File `ocr_engines.py` line 280-320: `self.reader.readtext(image)` called without `paragraph=True` parameter
- Chinese text benefits from contextual recognition (e.g., "越南" is a common phrase meaning "Vietnam")
- Independent character recognition increases misrecognition rate

**Solution:**
- Enable paragraph mode: `self.reader.readtext(image, paragraph=True, y_ths=-0.5)`
- `y_ths=-0.5` allows vertical tolerance for multi-line text blocks

### 4. **No Language Filtering in Double-Pass Merge**
The `_extract_text_double_pass` method merges results from both passes without filtering by language, causing duplication when Pass 2 (Tesseract) re-extracts Chinese/English text already captured by Pass 1 (EasyOCR).

**Evidence:**
- File `ocr_engines.py` line 850-950: Merge logic concatenates all text from both passes
- Pass 1 (EasyOCR): Extracts Chinese + English
- Pass 2 (Tesseract): May re-extract Chinese + English + Russian
- No filtering prevents duplication

**Solution:**
- Filter Pass 1 results: Keep only CJK (U+4E00-U+9FFF) + English (Latin alphabet)
- Filter Pass 2 results: Keep only Cyrillic (U+0400-U+04FF)
- Merge filtered results to produce clean, non-duplicated output

## Correctness Properties

Property 1: Bug Condition - Chinese Character Recognition with Softened Preprocessing

_For any_ input image containing Traditional Chinese characters where the bug condition holds (isBugCondition returns true), the fixed preprocessing function SHALL disable sharpening, reduce CLAHE clipLimit to 1.2, and the fixed EasyOCR extraction SHALL enable paragraph mode with `paragraph=True` and `y_ths=-0.5`, resulting in correct recognition of Chinese text like "越南製造" without garbage characters or fragmentation.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4**

Property 2: Preservation - Non-Chinese Text Recognition

_For any_ input that does NOT contain Traditional Chinese characters (isBugCondition returns false), the fixed code SHALL produce exactly the same behavior as the original code, preserving Russian Cyrillic recognition in Pass 2, English recognition in Pass 1, standard preprocessing (2x upscale) for non-Chinese text, and all existing confidence scoring and performance metrics.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7**

Property 3: Language-Specific Merge - No Duplication

_For any_ double-pass OCR operation, the fixed merge logic SHALL filter Pass 1 results to extract only CJK and English characters, filter Pass 2 results to extract only Cyrillic characters, and combine the filtered results to produce clean, non-duplicated multilingual text output.

**Validates: Requirements 2.5, 2.6, 2.7**

## Fix Implementation

### Changes Required

Assuming our root cause analysis is correct, the following changes are required:

#### **File 1**: `src/processing_layer/image_processor.py`

**Function**: `preprocess_for_ocr_aggressive()` (line 350-450)

**Specific Changes**:
1. **Disable Sharpening for Chinese**: Remove or skip sharpening step
   ```python
   # REMOVED: Sharpening for Chinese (breaks stroke continuity)
   # sharpen_kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]], dtype=np.float32)
   # sharpened = cv2.filter2D(upscaled, -1, sharpen_kernel)
   
   # Use upscaled image directly without sharpening
   logger.info("Skipped sharpening for Chinese (preserves stroke integrity)")
   ```

2. **Reduce CLAHE clipLimit to 1.2**: Change from 2.0 to 1.2
   ```python
   # MODERATE: Lower CLAHE clip limit (1.2 instead of 2.0)
   # Prevents over-enhancement that breaks Chinese character strokes
   clahe = cv2.createCLAHE(clipLimit=1.2, tileGridSize=(8, 8))
   enhanced = clahe.apply(upscaled)  # Apply to upscaled, not sharpened
   
   logger.info("Applied gentle CLAHE (clipLimit=1.2) for Chinese")
   ```

3. **Update Debug Image Labels**: Reflect changes in saved images
   ```python
   if save_debug:
       _save_debug_image(upscaled, '2_upscaled_3x_no_sharpen', debug_prefix)
       _save_debug_image(enhanced, '3_clahe_1.2_gentle', debug_prefix)
   ```

4. **Update Function Docstring**: Document Chinese-specific behavior
   ```python
   """
   Aggressive preprocessing for Chinese text (softened for stroke preservation)
   
   Uses:
   - 3x upscaling for high resolution
   - NO sharpening (preserves smooth strokes)
   - Gentle CLAHE (clipLimit=1.2) for contrast without distortion
   
   Specifically designed for Traditional Chinese characters with complex strokes.
   """
   ```

#### **File 2**: `src/processing_layer/ocr_engines.py`

**Class**: `EasyOCREngine`
**Function**: `extract_text()` (line 280-350)

**Specific Changes**:
1. **Enable Paragraph Mode for Chinese**: Add paragraph parameters to readtext call
   ```python
   # Detect if Chinese is in language list
   has_chinese = any(lang in self.lang_list for lang in ['ch_tra', 'ch_sim'])
   
   if has_chinese:
       # Enable paragraph mode for Chinese contextual recognition
       results = self.reader.readtext(
           image,
           paragraph=True,      # Recognize multi-character blocks
           y_ths=-0.5          # Vertical tolerance for multi-line blocks
       )
       logger.info("Enabled paragraph mode for Chinese (contextual recognition)")
   else:
       # Standard mode for non-Chinese
       results = self.reader.readtext(image)
   ```

2. **Add Logging for Paragraph Mode**: Confirm mode activation
   ```python
   if has_chinese:
       logger.info(f"EasyOCR paragraph mode: ENABLED (y_ths=-0.5)")
   else:
       logger.info(f"EasyOCR paragraph mode: DISABLED (standard)")
   ```

#### **File 3**: `src/processing_layer/ocr_engines.py`

**Class**: `HybridOCR`
**Function**: `_extract_text_double_pass()` (line 840-980)

**Specific Changes**:
1. **Add Language Filtering Helper Functions**: Create character set filters
   ```python
   def _filter_cjk_and_english(self, text: str) -> str:
       """
       Filter text to keep only CJK and English characters
       
       Args:
           text: Input text
           
       Returns:
           Filtered text with only CJK (U+4E00-U+9FFF) and English (Latin alphabet)
       """
       filtered = []
       for char in text:
           # Keep CJK characters
           if '\u4e00' <= char <= '\u9fff':
               filtered.append(char)
           # Keep English letters (uppercase and lowercase)
           elif 'A' <= char <= 'Z' or 'a' <= char <= 'z':
               filtered.append(char)
           # Keep digits and common punctuation
           elif char.isdigit() or char in ' .,;:!?-':
               filtered.append(char)
       
       return ''.join(filtered).strip()
   
   def _filter_cyrillic(self, text: str) -> str:
       """
       Filter text to keep only Cyrillic characters
       
       Args:
           text: Input text
           
       Returns:
           Filtered text with only Cyrillic (U+0400-U+04FF)
       """
       filtered = []
       for char in text:
           # Keep Cyrillic characters
           if '\u0400' <= char <= '\u04ff':
               filtered.append(char)
           # Keep digits and spaces
           elif char.isdigit() or char.isspace():
               filtered.append(char)
       
       return ''.join(filtered).strip()
   ```

2. **Apply Filtering in Pass 1 (EasyOCR)**: Filter for CJK + English only
   ```python
   # PASS 1: EasyOCR for Chinese (Traditional) + English
   logger.info("=" * 60)
   logger.info("PASS 1: EasyOCR (Traditional Chinese + English)...")
   logger.info("Language filtering: CJK + English ONLY")
   logger.info("=" * 60)
   try:
       if self.easy is not None:
           # ... (existing preprocessing code) ...
           
           easy_result = self.easy.extract_text(preprocessed_chinese, roi=None)
           
           if easy_result.success and easy_result.full_text:
               # FILTER: Keep only CJK + English
               filtered_text = self._filter_cjk_and_english(easy_result.full_text)
               
               logger.info(f"✓ Pass 1 SUCCESS (before filter): '{easy_result.full_text}'")
               logger.info(f"✓ Pass 1 SUCCESS (after filter): '{filtered_text}'")
               logger.info(f"   Confidence: {self._get_avg_confidence(easy_result)*100:.1f}%")
               logger.info(f"   Regions: {len(easy_result.regions)}")
               
               if filtered_text:
                   all_regions.extend(easy_result.regions)
                   all_text_parts.append(filtered_text)
               else:
                   logger.warning("Pass 1 filtered text is empty (no CJK/English found)")
           else:
               logger.warning(f"✗ Pass 1 FAILED: {easy_result.error_message}")
       else:
           logger.warning("EasyOCR not available for Pass 1")
   except Exception as e:
       logger.error(f"Pass 1 (EasyOCR Traditional Chinese) failed: {e}")
   ```

3. **Apply Filtering in Pass 2 (Tesseract)**: Filter for Cyrillic only
   ```python
   # PASS 2: Tesseract for Russian (Cyrillic only)
   logger.info("=" * 60)
   logger.info("PASS 2: Tesseract (Russian Cyrillic only)...")
   logger.info("Language filtering: Cyrillic ONLY (prevents duplication)")
   logger.info("=" * 60)
   try:
       # ... (existing preprocessing code) ...
       
       russian_result = tesseract_russian.extract_text(preprocessed_russian, roi=None)
       
       if russian_result.success and russian_result.full_text:
           # FILTER: Only keep Cyrillic characters
           filtered_cyrillic = self._filter_cyrillic(russian_result.full_text)
           
           logger.info(f"✓ Pass 2 SUCCESS (before filter): '{russian_result.full_text}'")
           logger.info(f"✓ Pass 2 SUCCESS (after filter): '{filtered_cyrillic}'")
           logger.info(f"   Confidence: {self._get_avg_confidence(russian_result)*100:.1f}%")
           logger.info(f"   Regions: {len(russian_result.regions)}")
           
           if filtered_cyrillic:
               # Only add regions with Cyrillic content
               cyrillic_regions = [r for r in russian_result.regions 
                                   if any('\u0400' <= c <= '\u04ff' for c in r.text)]
               all_regions.extend(cyrillic_regions)
               all_text_parts.append(filtered_cyrillic)
           else:
               logger.info("✓ Pass 2 completed but no Cyrillic found (skipping)")
       else:
           logger.warning(f"✗ Pass 2 FAILED: {russian_result.error_message}")
   except Exception as e:
       logger.error(f"Pass 2 (Tesseract Russian) failed: {e}")
   ```

4. **Update Merge Logging**: Reflect filtered results
   ```python
   logger.info("=" * 60)
   logger.info(f"DOUBLE-PASS MERGE COMPLETE (Language-Filtered):")
   logger.info(f"  Pass 1 (CJK + English): {all_text_parts[0] if len(all_text_parts) > 0 else 'N/A'}")
   logger.info(f"  Pass 2 (Cyrillic only): {all_text_parts[1] if len(all_text_parts) > 1 else 'N/A'}")
   logger.info(f"  Final merged text: '{merged_text}'")
   logger.info(f"  Total regions: {len(all_regions)}")
   logger.info(f"  Average confidence: {avg_confidence*100:.1f}%")
   logger.info(f"  Processing time: {processing_time:.3f}s")
   logger.info("=" * 60)
   ```

### Performance Optimization Strategy

**Goal**: Maintain or improve processing time from previous optimizations (baseline: ~9-10s for double-pass).

**Optimizations**:

1. **Reduced Preprocessing Overhead**: Removing sharpening step saves ~50-100ms per pass
   - Before: Upscale (200ms) + Sharpen (50ms) + CLAHE (50ms) = 300ms
   - After: Upscale (200ms) + CLAHE (50ms) = 250ms
   - Savings: ~50ms per pass, ~100ms total for double-pass

2. **Efficient Character Filtering**: Use Unicode range checks (O(n) complexity)
   - Filter operations are linear in text length
   - Typical label text: 10-50 characters
   - Filtering overhead: < 1ms per pass
   - Negligible impact on total processing time

3. **Paragraph Mode Efficiency**: EasyOCR paragraph mode may slightly increase processing time
   - Paragraph mode adds contextual analysis overhead
   - Estimated overhead: +100-200ms for Pass 1
   - Trade-off: Accuracy improvement justifies slight time increase

4. **PSM 6 Optimization for Pass 2**: Already implemented (faster than PSM 3)
   - PSM 6 (uniform block) is optimized for single-language text
   - Faster than PSM 3 (automatic page segmentation)
   - Maintains existing optimization

**Expected Performance**:
- Pass 1 (EasyOCR with paragraph mode): ~5-6s (slight increase from paragraph mode)
- Pass 2 (Tesseract with PSM 6): ~4-5s (unchanged)
- Filtering overhead: < 5ms total
- **Total: ~9-11s** (within acceptable range, no significant regression)

**Performance Monitoring**:
- Log processing time for each pass
- Log filtering time separately
- Alert if total time exceeds 12s (20% regression threshold)

## Testing Strategy

### Validation Approach

The testing strategy follows a two-phase approach: first, surface counterexamples that demonstrate the bug on unfixed code, then verify the fix works correctly and preserves existing behavior.

### Exploratory Bug Condition Checking

**Goal**: Surface counterexamples that demonstrate the bug BEFORE implementing the fix. Confirm or refute the root cause analysis. If we refute, we will need to re-hypothesize.

**Test Plan**: Write tests that process Traditional Chinese labels with the current aggressive preprocessing and assert that characters are recognized correctly. Run these tests on the UNFIXED code to observe failures and understand the root cause.

**Test Cases**:
1. **Chinese Character Misrecognition Test**: Process label with "越南" (will fail on unfixed code - produces "趱南")
2. **Multi-Character Fragmentation Test**: Process label with "越南製造" (will fail on unfixed code - fragmented recognition)
3. **Duplicate Text in Merge Test**: Process label with "越南製造 SIZE" in double-pass (will fail on unfixed code - duplicated text)
4. **Mixed Script Duplication Test**: Process label with "越南製造 РАЗМЕР" (will fail on unfixed code - English duplicated)

**Expected Counterexamples**:
- Chinese characters misrecognized as garbage due to broken strokes
- Multi-character text fragmented without contextual understanding
- Duplicate text in merge due to lack of language filtering
- Possible causes: excessive sharpening, high CLAHE, missing paragraph mode, no language filtering

### Fix Checking

**Goal**: Verify that for all inputs where the bug condition holds, the fixed function produces the expected behavior.

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition(input) DO
  # Apply softened preprocessing
  preprocessed := preprocess_for_ocr_aggressive_softened(input.image)
  ASSERT preprocessed.no_sharpening_applied
  ASSERT preprocessed.clahe_clipLimit = 1.2
  
  # Apply EasyOCR with paragraph mode
  ocr_result := EasyOCR.extract_text(preprocessed, paragraph=True, y_ths=-0.5)
  ASSERT ocr_result.full_text CONTAINS expected_chinese_characters
  ASSERT ocr_result.full_text NOT CONTAINS garbage_characters
  
  # Apply language-filtered merge (if double-pass)
  IF double_pass_required THEN
    pass1_filtered := filter_cjk_and_english(pass1_result)
    pass2_filtered := filter_cyrillic(pass2_result)
    merged := pass1_filtered + " " + pass2_filtered
    ASSERT merged NOT CONTAINS duplicate_text
  END IF
END FOR
```

### Preservation Checking

**Goal**: Verify that for all inputs where the bug condition does NOT hold, the fixed function produces the same result as the original function.

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition(input) DO
  # Original behavior
  original_result := original_pipeline(input.image)
  
  # Fixed behavior
  fixed_result := fixed_pipeline(input.image)
  
  # Assert identical behavior
  ASSERT fixed_result.full_text = original_result.full_text
  ASSERT fixed_result.confidence = original_result.confidence
  ASSERT fixed_result.processing_time <= original_result.processing_time + 1.0s
  ASSERT fixed_result.regions = original_result.regions
END FOR
```

**Testing Approach**: Property-based testing is recommended for preservation checking because:
- It generates many test cases automatically across the input domain
- It catches edge cases that manual unit tests might miss
- It provides strong guarantees that behavior is unchanged for all non-buggy inputs

**Test Plan**: Observe behavior on UNFIXED code first for Russian/English labels, then write property-based tests capturing that behavior.

**Test Cases**:
1. **Russian Cyrillic Preservation**: Observe that Russian labels like "РАЗМЕР" work correctly on unfixed code, then write test to verify this continues after fix
2. **English-Only Preservation**: Observe that English labels work correctly on unfixed code, then write test to verify this continues after fix
3. **Russian + English Preservation**: Observe that double-pass without Chinese works correctly on unfixed code, then write test to verify this continues after fix
4. **Performance Preservation**: Observe that processing time is within acceptable range on unfixed code, then write test to verify no significant regression after fix

### Unit Tests

- Test `preprocess_for_ocr_aggressive` with Chinese text → verify no sharpening applied, CLAHE clipLimit=1.2
- Test `EasyOCREngine.extract_text` with Chinese text → verify paragraph mode enabled (`paragraph=True, y_ths=-0.5`)
- Test `_filter_cjk_and_english` with mixed text "越南 SIZE РАЗМЕР" → expected "越南 SIZE"
- Test `_filter_cyrillic` with mixed text "越南 SIZE РАЗМЕР" → expected "РАЗМЕР"
- Test edge case: Empty text filtering → expected empty string (no crash)
- Test edge case: Text with only punctuation → expected empty string after filtering

### Property-Based Tests

- Generate random Chinese labels and verify correct recognition without garbage characters
- Generate random mixed-script labels (Chinese + Russian) and verify no duplication in merge
- Generate random English labels and verify behavior identical to unfixed code
- Test across many image sizes (100x100 to 1000x1000) to verify performance < 12s

### Integration Tests

- Test full pipeline: Load Chinese label image → soften preprocess → EasyOCR with paragraph mode → verify correct text
- Test double-pass with Chinese + Russian: Load mixed label → Pass 1 (CJK+English) → Pass 2 (Cyrillic) → merge with filtering → verify clean output
- Test preservation: Load Russian-only label → verify identical behavior to unfixed code
- Test logging: Verify console output shows filtering details, paragraph mode status, and processing times


# ROI Selector Critical Bugs Fix - Bugfix Design

## Overview

This design addresses 3 critical bugs in the Template Management Dialog that completely block template creation functionality:

1. **Bug 1 (HIGHEST)**: Canvas Widget Lifecycle Error - ValueError when canvas.winfo_exists() returns False, causing crashes during ROI selection initialization
2. **Bug 2 (HIGH)**: ROI State Conflict / Overlap Drawing - ROI callback not triggered immediately, canvas bindings conflict when switching between ROI selections
3. **Bug 3 (MEDIUM)**: OCR Incomplete Text Extraction - Tesseract --psm 7 (single line mode) fails on multi-line text, particularly severe with foreign languages (Chinese, Russian, Greek)

**Fix Strategy**:
- **Bug 1**: Add canvas validation before binding events, implement graceful error handling
- **Bug 2**: Implement proper cleanup with `unbind()` method, ensure immediate callback triggering
- **Bug 3**: Switch to multi-line PSM modes (--psm 6 or --psm 3), add multi-language support, prioritize PaddleOCR for CJK text, improve preprocessing

**Impact**: These fixes will restore template creation capability and improve OCR accuracy for international labels.

## Glossary

- **Bug_Condition (C)**: The condition that triggers each bug
- **Property (P)**: The desired behavior when the bug condition is met
- **Preservation**: Existing functionality that must remain unchanged by the fix
- **ROISelector**: Class in `src/presentation_layer/template_dialog.py` that handles interactive ROI selection with mouse
- **Canvas Widget**: Tkinter Canvas object used for image display and ROI drawing
- **winfo_exists()**: Tkinter method that returns True if widget is valid and not destroyed
- **PSM (Page Segmentation Mode)**: Tesseract parameter controlling how text layout is analyzed (--psm 7 = single line, --psm 6 = uniform block, --psm 3 = automatic)
- **PaddleOCR**: Alternative OCR engine with superior CJK (Chinese, Japanese, Korean) language support
- **CLAHE**: Contrast Limited Adaptive Histogram Equalization - preprocessing technique for improving text visibility

## Bug Details

### Bug 1: Canvas Widget Lifecycle Error

#### Bug Condition

The bug manifests when the canvas widget is not fully initialized or has been destroyed before ROISelector attempts to bind mouse events. The `ROISelector.__init__()` method calls `canvas.bind()` without first validating that the canvas exists and is accessible.

**Formal Specification:**
```
FUNCTION isBugCondition_CanvasLifecycle(input)
  INPUT: input of type CanvasCreationContext {canvas: tk.Canvas, image: np.ndarray, callback: function}
  OUTPUT: boolean
  
  RETURN (NOT input.canvas.winfo_exists()) OR (input.canvas_not_fully_rendered)
END FUNCTION
```

#### Examples

- **Example 1**: User clicks "Select Recto ROI" button immediately after image upload → Canvas widget path becomes invalid between button click and ROISelector instantiation → **CRASH with ValueError**
- **Example 2**: Canvas widget created but not yet rendered (winfo_exists() returns False) → ROISelector.__init__() attempts to bind events → **CRASH with ValueError**
- **Example 3**: Canvas widget destroyed by parent window before ROISelector cleanup → Subsequent operations fail → **CRASH**
- **Edge Case**: Canvas widget valid and fully rendered → ROISelector binds successfully → **WORKS CORRECTLY** (must preserve this)

### Bug 2: ROI State Conflict / Overlap Drawing

#### Bug Condition

The bug manifests when creating a new ROISelector instance without properly cleaning up the previous instance. Canvas event bindings (<ButtonPress-1>, <B1-Motion>, <ButtonRelease-1>) are not removed, causing multiple ROISelector instances to respond to the same mouse events simultaneously.

**Formal Specification:**
```
FUNCTION isBugCondition_ROIStateConflict(input)
  INPUT: input of type ROISelectorSequence {previous_selector: ROISelector, canvas: tk.Canvas}
  OUTPUT: boolean
  
  RETURN (input.previous_selector_exists) AND (NOT input.previous_selector_unbound)
END FUNCTION
```

#### Examples

- **Example 1**: User draws Recto ROI → Callback not triggered immediately → User clicks "Select Verso ROI" → Previous ROI suddenly appears (overlap) → **BROKEN UX**
- **Example 2**: User switches between ROI selection buttons multiple times → Canvas bindings accumulate → Multiple rectangles drawn simultaneously → **BROKEN UX**
- **Example 3**: User completes ROI selection → Callback triggers immediately → User switches to new ROI → Previous bindings properly removed → **WORKS CORRECTLY** (target behavior)
- **Edge Case**: Single ROISelector instance without switching → Works correctly → **MUST PRESERVE**

### Bug 3: OCR Incomplete Text Extraction

#### Bug Condition

The bug manifests when OCR processes multi-line text using Tesseract's --psm 7 (single line mode). This mode is inappropriate for labels with multiple lines of text, resulting in incomplete character extraction. The issue is particularly severe with foreign languages (Chinese, Russian, Greek) where character recognition requires proper multi-line segmentation.

**Formal Specification:**
```
FUNCTION isBugCondition_OCRIncomplete(input)
  INPUT: input of type OCRInput {image: np.ndarray, roi: ROI, text_layout: string}
  OUTPUT: boolean
  
  RETURN (input.text_layout == "multi-line") OR 
         (input.contains_cjk_characters) OR
         (input.current_psm_mode == "--psm 7")
END FUNCTION
```

#### Examples

- **Example 1**: Label with "MADE IN\nVIETNAM" (2 lines) → Tesseract --psm 7 extracts only "MADE IN" → **INCOMPLETE TEXT** (missing "VIETNAM")
- **Example 2**: Chinese label "中国制造\n100%棉" → Tesseract --psm 7 with lang=eng extracts gibberish → **INCORRECT TEXT**
- **Example 3**: Russian label "СДЕЛАНО В\nРОССИИ" → Tesseract --psm 7 misses Cyrillic characters → **INCOMPLETE TEXT**
- **Example 4**: Single-line label "MADE IN USA" → Tesseract --psm 7 extracts correctly → **WORKS CORRECTLY** (must preserve)

## Expected Behavior

### Bug 1: Canvas Validation

**Correct Behavior:**
- WHEN user clicks "Select Recto ROI" button THEN system SHALL validate canvas.winfo_exists() before creating ROISelector
- WHEN canvas is invalid or destroyed THEN system SHALL raise clear ValueError with message "Canvas widget is invalid or destroyed"
- WHEN ROISelector.__init__() is called THEN system SHALL wrap canvas.bind() calls in try-except blocks
- WHEN binding fails THEN system SHALL provide meaningful error message to user via messagebox

### Bug 2: Proper State Cleanup

**Correct Behavior:**
- WHEN user completes drawing ROI (mouse up) THEN system SHALL immediately trigger callback with ROI coordinates
- WHEN user clicks new ROI selection button THEN system SHALL call previous_selector.unbind() before creating new ROISelector
- WHEN ROISelector.unbind() is called THEN system SHALL remove all canvas event bindings (<ButtonPress-1>, <B1-Motion>, <ButtonRelease-1>)
- WHEN new ROISelector is created THEN system SHALL start with clean state (start_x=None, start_y=None, rect_id=None, current_roi=None)

### Bug 3: Complete Text Extraction

**Correct Behavior:**
- WHEN OCR processes multi-line text THEN system SHALL use --psm 6 (uniform block) or --psm 3 (automatic page segmentation)
- WHEN label contains CJK characters THEN system SHALL use multi-language config: "lang": "eng+chi_sim+rus+ell"
- WHEN template has Chinese characters THEN system SHALL prioritize PaddleOCR over Tesseract
- WHEN preprocessing is applied THEN system SHALL optimize Gaussian blur kernel and CLAHE parameters for maximum text detection

### Preservation Requirements

**Unchanged Behaviors:**
- **Bug 1**: Valid canvas with proper initialization SHALL CONTINUE TO bind mouse events successfully
- **Bug 1**: ROI drawing with mouse drag SHALL CONTINUE TO work correctly
- **Bug 1**: ROI callback with correct coordinates SHALL CONTINUE TO trigger
- **Bug 2**: Single ROISelector instance SHALL CONTINUE TO work without issues
- **Bug 2**: ROI coordinate calculation with display scale adjustment SHALL CONTINUE TO work correctly
- **Bug 2**: Minimum ROI size validation (>10x10 pixels) SHALL CONTINUE TO work
- **Bug 3**: Single-line OCR with current settings SHALL CONTINUE TO extract text with high accuracy
- **Bug 3**: OCR processing time SHALL CONTINUE TO meet performance target (<400ms per image)
- **Bug 3**: Text similarity calculation SHALL CONTINUE TO use normalized Levenshtein distance
- **Bug 3**: Preprocessing for clean label images SHALL CONTINUE TO produce binary images suitable for OCR

## Hypothesized Root Cause

### Bug 1: Canvas Widget Lifecycle Error

Based on the bug description and code analysis, the root causes are:

1. **Missing Canvas Validation**: ROISelector.__init__() does not check canvas.winfo_exists() before attempting to bind events
   - Line 67-72 in template_dialog.py: Direct canvas.bind() calls without validation
   - No try-except wrapper around binding operations

2. **Timing Issue**: Canvas widget may not be fully rendered when ROISelector is instantiated
   - Button click handler creates ROISelector immediately
   - Canvas may still be in initialization phase

3. **No Error Handling**: Binding failures raise unhandled exceptions
   - No graceful degradation
   - No user-friendly error messages

### Bug 2: ROI State Conflict / Overlap Drawing

Based on the bug description and code analysis, the root causes are:

1. **Missing Cleanup Method**: Original ROISelector class lacks unbind() method
   - No way to remove canvas event bindings when switching ROI selections
   - Bindings accumulate with each new ROISelector instance

2. **No State Reset**: Previous ROISelector state persists when creating new instance
   - start_x, start_y, rect_id, current_roi not cleared
   - Multiple ROISelector instances respond to same events

3. **Callback Timing**: Callback may not trigger immediately after mouse up
   - Possible race condition in event handling
   - ROI appears only after switching buttons

### Bug 3: OCR Incomplete Text Extraction

Based on the bug description and code analysis, the root causes are:

1. **Inappropriate PSM Mode**: config.json uses "--psm 7" (single line mode) for all text
   - Line 28 in config.json: "config": "--psm 7 --oem 3"
   - Single line mode fails on multi-line labels

2. **Single Language Support**: Tesseract configured only for English
   - Line 27 in config.json: "lang": "eng"
   - No support for Chinese, Russian, Greek characters

3. **No Engine Selection Logic**: System always uses Tesseract, never PaddleOCR
   - No detection of CJK characters to trigger PaddleOCR
   - PaddleOCR has superior CJK support but is unused

4. **Suboptimal Preprocessing**: Current Gaussian blur and CLAHE parameters may not be optimal
   - Line 36-39 in config.json: gaussian_kernel_size [3,3], clahe_clip_limit 2.0
   - May need tuning for better character recognition

## Correctness Properties

Property 1: Bug Condition - Canvas Validation Before Binding

_For any_ canvas creation context where the canvas widget is invalid or not fully initialized (isBugCondition_CanvasLifecycle returns true), the fixed ROISelector.__init__() SHALL validate canvas.winfo_exists() and raise a clear ValueError without crashing, allowing the system to display a user-friendly error message.

**Validates: Requirements 2.1, 2.2, 2.3**

Property 2: Preservation - Valid Canvas Continues to Work

_For any_ canvas creation context where the canvas widget is valid and fully initialized (isBugCondition_CanvasLifecycle returns false), the fixed ROISelector SHALL bind mouse events successfully and function identically to the original implementation, preserving all existing ROI selection functionality.

**Validates: Requirements 3.1, 3.2, 3.3**

Property 3: Bug Condition - Proper State Cleanup Between Selections

_For any_ ROI selector sequence where a previous ROISelector exists without proper cleanup (isBugCondition_ROIStateConflict returns true), the fixed code SHALL call unbind() on the previous selector before creating a new one, ensuring all canvas event bindings are removed and state is reset, causing callbacks to trigger immediately without overlap.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5**

Property 4: Preservation - Single ROISelector Continues to Work

_For any_ ROI selection where no previous ROISelector exists (isBugCondition_ROIStateConflict returns false), the fixed code SHALL create and operate the ROISelector identically to the original implementation, preserving all existing functionality for single ROI selections.

**Validates: Requirements 3.1, 3.2, 3.3**

Property 5: Bug Condition - Complete Multi-Line Text Extraction

_For any_ OCR input where the text is multi-line or contains CJK characters (isBugCondition_OCRIncomplete returns true), the fixed OCR system SHALL use appropriate PSM mode (--psm 6 or --psm 3), multi-language configuration, and prioritize PaddleOCR for CJK text, extracting at least 95% of visible characters within 400ms.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4**

Property 6: Preservation - Single-Line OCR Continues to Work

_For any_ OCR input where the text is single-line without CJK characters (isBugCondition_OCRIncomplete returns false), the fixed OCR system SHALL produce identical results to the original implementation, preserving high accuracy and performance for simple text extraction.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4**

## Fix Implementation

### Bug 1: Canvas Widget Lifecycle Error

Assuming our root cause analysis is correct:

**File**: `src/presentation_layer/template_dialog.py`

**Class**: `ROISelector`

**Specific Changes**:

1. **Add Canvas Validation in __init__()**: 
   - Before line 67 (first canvas.bind() call), add canvas.winfo_exists() check
   - Raise ValueError with clear message if canvas is invalid
   - Implementation:
     ```python
     if not canvas.winfo_exists():
         raise ValueError("Canvas widget is invalid or destroyed. Cannot create ROISelector.")
     ```

2. **Wrap Binding Operations in Try-Except**:
   - Wrap lines 67-72 (canvas.bind() calls) in try-except block
   - Catch exceptions and raise ValueError with meaningful message
   - Implementation:
     ```python
     try:
         self.canvas.bind("<ButtonPress-1>", self._on_mouse_down)
         self.canvas.bind("<B1-Motion>", self._on_mouse_drag)
         self.canvas.bind("<ButtonRelease-1>", self._on_mouse_up)
     except Exception as e:
         logger.error(f"Failed to bind mouse events to canvas: {e}")
         raise ValueError(f"Failed to bind mouse events to canvas: {e}")
     ```

3. **Add Canvas Validation in Button Handlers**:
   - In `_on_select_recto_roi()`, `_on_select_verso_roi()`, `_on_select_washing_roi()` methods
   - Before creating ROISelector, check canvas.winfo_exists()
   - Show error messagebox if canvas is invalid
   - Implementation:
     ```python
     if not self.image_canvas.winfo_exists():
         messagebox.showerror("Error", "Canvas is not available. Please try uploading the image again.")
         return
     ```

4. **Add Logging**: Add logger.error() calls for debugging canvas lifecycle issues

### Bug 2: ROI State Conflict / Overlap Drawing

Assuming our root cause analysis is correct:

**File**: `src/presentation_layer/template_dialog.py`

**Class**: `ROISelector`

**Specific Changes**:

1. **Implement unbind() Method**:
   - Add new method to ROISelector class (after line 115)
   - Unbind all three mouse events: <ButtonPress-1>, <B1-Motion>, <ButtonRelease-1>
   - Handle case where canvas may already be destroyed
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

2. **Call unbind() Before Creating New ROISelector**:
   - In `_on_select_recto_roi()`, `_on_select_verso_roi()`, `_on_select_washing_roi()` methods
   - Before creating new ROISelector instance, check if previous selector exists
   - Call unbind() on previous selector
   - Implementation:
     ```python
     # Clean up previous ROISelector before creating new one
     if hasattr(self, 'roi_selector') and self.roi_selector is not None:
         self.roi_selector.unbind()
     ```

3. **Store ROISelector Instance**: 
   - Store ROISelector instance as `self.roi_selector` in TemplateManagementDialog
   - Allows cleanup before creating new instance

4. **Ensure Immediate Callback Triggering**:
   - Verify callback is called in `_on_mouse_up()` method (line 108-111)
   - Current implementation already calls callback immediately - no change needed

### Bug 3: OCR Incomplete Text Extraction

Assuming our root cause analysis is correct:

**File 1**: `config/config.json`

**Specific Changes**:

1. **Change Tesseract PSM Mode**:
   - Line 28: Change from "--psm 7 --oem 3" to "--psm 6 --oem 3"
   - --psm 6 = Assume uniform block of text (better for multi-line)
   - Alternative: "--psm 3 --oem 3" for automatic page segmentation

2. **Add Multi-Language Support**:
   - Line 27: Change from "lang": "eng" to "lang": "eng+chi_sim+rus+ell"
   - Supports English, Simplified Chinese, Russian, Greek
   - Requires Tesseract language packs installed

3. **Update PaddleOCR Configuration**:
   - Line 31: Change from "lang": "en" to "lang": "ch" for better CJK support
   - Or use "lang": "chinese_cht_en" for traditional Chinese + English

4. **Optimize Preprocessing Parameters** (optional):
   - Line 37: Consider increasing gaussian_kernel_size to [5, 5] for better noise reduction
   - Line 39: Consider adjusting clahe_clip_limit to 3.0 for better contrast

**File 2**: `src/processing_layer/simple_ocr.py`

**Specific Changes**:

1. **Update TesseractOCR Default Config**:
   - Line 127: Change default config parameter from '--psm 6' to '--psm 6' (already correct, but verify)
   - Ensure default lang supports multi-language: 'eng+chi_sim+rus+ell'

2. **Add CJK Detection Logic** (new method):
   - Add method to detect if text contains CJK characters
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

3. **Add Engine Selection Logic** (new method in TemplateManager):
   - Add method to choose between Tesseract and PaddleOCR based on content
   - Prioritize PaddleOCR for CJK text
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

4. **Update _extract_text_tesseract() Method**:
   - Modify to use engine selection logic
   - Fall back to Tesseract if PaddleOCR fails

**File 3**: `src/application_layer/template_manager.py`

**Specific Changes**:

1. **Initialize Both OCR Engines**:
   - Initialize both TesseractOCR and PaddleOCR in __init__()
   - Use configuration from config.json

2. **Update _extract_text_tesseract() Method**:
   - Rename to _extract_text() for clarity
   - Implement engine selection logic
   - Try PaddleOCR first for CJK, fall back to Tesseract

## Testing Strategy

### Validation Approach

The testing strategy follows a two-phase approach: first, surface counterexamples that demonstrate the bugs on unfixed code, then verify the fixes work correctly and preserve existing behavior.

### Exploratory Bug Condition Checking

**Goal**: Surface counterexamples that demonstrate the bugs BEFORE implementing the fix. Confirm or refute the root cause analysis. If we refute, we will need to re-hypothesize.

#### Bug 1: Canvas Lifecycle Error

**Test Plan**: Write unit tests that simulate canvas widget lifecycle issues. Create scenarios where canvas is invalid or not fully initialized. Run these tests on the UNFIXED code to observe failures and understand the root cause.

**Test Cases**:
1. **Invalid Canvas Test**: Create ROISelector with canvas where winfo_exists() returns False (will crash on unfixed code)
2. **Destroyed Canvas Test**: Create ROISelector, destroy canvas, attempt operations (will crash on unfixed code)
3. **Timing Test**: Create ROISelector immediately after canvas creation without update() call (may crash on unfixed code)
4. **Valid Canvas Test**: Create ROISelector with properly initialized canvas (should work on unfixed code)

**Expected Counterexamples**:
- ValueError: "Canvas widget is invalid or destroyed"
- TclError: "invalid command name"
- Possible causes: missing validation, no error handling, timing issues

#### Bug 2: ROI State Conflict

**Test Plan**: Write unit tests that simulate sequential ROI selections without cleanup. Create multiple ROISelector instances on the same canvas. Run these tests on the UNFIXED code to observe overlap and callback timing issues.

**Test Cases**:
1. **Sequential Selection Test**: Create ROISelector for Recto, then Verso without cleanup (will show overlap on unfixed code)
2. **Callback Timing Test**: Draw ROI and verify callback triggers immediately (will fail on unfixed code)
3. **Multiple Bindings Test**: Create 3 ROISelector instances sequentially, verify only last one responds (will fail on unfixed code)
4. **Single Selection Test**: Create single ROISelector and use normally (should work on unfixed code)

**Expected Counterexamples**:
- Callback not triggered immediately after mouse up
- Multiple rectangles drawn simultaneously
- Previous ROI appears when switching buttons
- Possible causes: missing unbind() method, accumulated bindings, state not reset

#### Bug 3: OCR Incomplete Text

**Test Plan**: Write unit tests with multi-line label images and foreign language text. Run OCR with current --psm 7 configuration. Run these tests on the UNFIXED code to observe incomplete text extraction.

**Test Cases**:
1. **Multi-Line English Test**: Label with "MADE IN\nVIETNAM" → Tesseract --psm 7 (will extract incomplete text on unfixed code)
2. **Chinese Text Test**: Label with "中国制造\n100%棉" → Tesseract lang=eng (will extract gibberish on unfixed code)
3. **Russian Text Test**: Label with "СДЕЛАНО В\nРОССИИ" → Tesseract --psm 7 (will miss characters on unfixed code)
4. **Single-Line Test**: Label with "MADE IN USA" → Tesseract --psm 7 (should work on unfixed code)

**Expected Counterexamples**:
- Incomplete text extraction (missing second line)
- Incorrect character recognition for CJK text
- Low confidence scores
- Possible causes: inappropriate PSM mode, single language config, no engine selection

### Fix Checking

**Goal**: Verify that for all inputs where the bug condition holds, the fixed function produces the expected behavior.

#### Bug 1: Canvas Validation

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition_CanvasLifecycle(input) DO
  result := ROISelector.__init__'(input.canvas, input.image, input.callback)
  ASSERT (result.raises_clear_error) AND (no_crash) AND (error_message_shown_to_user)
END FOR
```

**Test Implementation**: Unit tests with invalid canvas scenarios, verify ValueError raised with clear message

#### Bug 2: State Cleanup

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition_ROIStateConflict(input) DO
  result := create_new_ROISelector'(input)
  ASSERT (input.previous_bindings_removed) AND 
         (input.state_reset) AND 
         (result.callback_triggers_immediately) AND
         (no_overlap_drawing)
END FOR
```

**Test Implementation**: Unit tests with sequential ROI selections, verify unbind() called and callback triggers immediately

#### Bug 3: Complete Text Extraction

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition_OCRIncomplete(input) DO
  result := extract_text'(input.image, input.roi)
  ASSERT (result.character_coverage >= 0.95) AND 
         (result.processing_time < 400ms) AND
         (result.handles_cjk_correctly)
END FOR
```

**Test Implementation**: Unit tests with multi-line and CJK text images, verify 95%+ character extraction

### Preservation Checking

**Goal**: Verify that for all inputs where the bug condition does NOT hold, the fixed function produces the same result as the original function.

#### Bug 1: Valid Canvas Preservation

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition_CanvasLifecycle(input) DO
  ASSERT ROISelector.__init__(input) = ROISelector.__init__'(input)
END FOR
```

**Testing Approach**: Property-based testing is recommended for preservation checking because:
- It generates many test cases automatically across the input domain
- It catches edge cases that manual unit tests might miss
- It provides strong guarantees that behavior is unchanged for all non-buggy inputs

**Test Plan**: Observe behavior on UNFIXED code first for valid canvas scenarios, then write property-based tests capturing that behavior.

**Test Cases**:
1. **Valid Canvas Binding**: Verify canvas.bind() succeeds with valid canvas
2. **ROI Drawing**: Verify mouse drag draws rectangles correctly
3. **Callback Triggering**: Verify callback receives correct ROI coordinates
4. **Coordinate Calculation**: Verify display scale adjustment works correctly

#### Bug 2: Single ROISelector Preservation

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition_ROIStateConflict(input) DO
  ASSERT create_ROISelector(input) = create_ROISelector'(input)
END FOR
```

**Test Plan**: Observe behavior on UNFIXED code first for single ROI selection, then write property-based tests capturing that behavior.

**Test Cases**:
1. **Single Selection**: Verify single ROISelector works without issues
2. **Coordinate Accuracy**: Verify ROI coordinates match mouse drag area
3. **Minimum Size Validation**: Verify ROI >10x10 pixels accepted
4. **Display Scale**: Verify scale adjustment preserves accuracy

#### Bug 3: Single-Line OCR Preservation

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition_OCRIncomplete(input) DO
  ASSERT extract_text(input) = extract_text'(input)
END FOR
```

**Test Plan**: Observe behavior on UNFIXED code first for single-line English text, then write property-based tests capturing that behavior.

**Test Cases**:
1. **Single-Line Accuracy**: Verify single-line text extracted with high accuracy
2. **Performance**: Verify OCR completes within 400ms
3. **Similarity Calculation**: Verify Levenshtein distance calculation unchanged
4. **Preprocessing**: Verify binary image quality maintained

### Unit Tests

#### Bug 1: Canvas Lifecycle
- Test canvas validation with invalid canvas (winfo_exists() = False)
- Test canvas validation with destroyed canvas
- Test error handling with meaningful error messages
- Test valid canvas continues to work

#### Bug 2: ROI State Conflict
- Test unbind() method removes all canvas bindings
- Test sequential ROI selections with cleanup
- Test callback triggers immediately after mouse up
- Test single ROI selection continues to work

#### Bug 3: OCR Incomplete Text
- Test multi-line text extraction with --psm 6
- Test CJK text extraction with multi-language config
- Test PaddleOCR prioritization for Chinese text
- Test single-line text continues to work

### Property-Based Tests

#### Bug 1: Canvas Lifecycle
- Generate random canvas states (valid, invalid, destroyed)
- Verify appropriate behavior for each state
- Verify valid canvas always works correctly

#### Bug 2: ROI State Conflict
- Generate random sequences of ROI selections
- Verify cleanup always occurs between selections
- Verify callbacks always trigger immediately
- Verify no overlap drawing occurs

#### Bug 3: OCR Incomplete Text
- Generate random label images with varying text layouts
- Verify character coverage >= 95% for multi-line text
- Verify processing time < 400ms
- Verify single-line text accuracy preserved

### Integration Tests

#### Bug 1: Canvas Lifecycle
- Test full template creation workflow with valid canvas
- Test error recovery when canvas becomes invalid
- Test user sees meaningful error messages

#### Bug 2: ROI State Conflict
- Test full workflow: Recto selection → Verso selection → Washing selection
- Test switching between ROI selections multiple times
- Test ROI rectangles display correctly without overlap

#### Bug 3: OCR Incomplete Text
- Test full template creation with multi-line labels
- Test full template creation with Chinese labels
- Test full template creation with Russian labels
- Test OCR results display correctly in preview
- Test templates save correctly to database

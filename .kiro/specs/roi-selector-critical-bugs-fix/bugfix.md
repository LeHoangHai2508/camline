# Bugfix Requirements Document

## Introduction

The Template Management Dialog in the Cam AI system has 3 critical bugs that completely block template creation functionality. These bugs affect the ROI (Region of Interest) selection workflow and OCR text extraction quality. The bugs must be fixed in priority order to restore template creation capability.

**Affected Components**:
- `src/presentation_layer/template_dialog.py` (ROISelector class)
- `src/processing_layer/simple_ocr.py` (OCR configuration)

**Impact**: Template creation workflow is completely blocked. Users cannot create new templates, which prevents the entire inspection system from functioning with new label types.

**Priority Order**:
1. **Bug 1** (HIGHEST): Canvas Widget Lifecycle Error - BLOCKING
2. **Bug 2** (HIGH): ROI State Conflict / Overlap Drawing - BLOCKING
3. **Bug 3** (MEDIUM): OCR Incomplete Text Extraction - QUALITY ISSUE

---

## Bug Analysis

### Bug 1: Canvas Widget Lifecycle Error

#### Current Behavior (Defect)

1.1 WHEN user clicks "Select Recto ROI" button THEN the system crashes with `ValueError: Canvas widget is invalid or destroyed`

1.2 WHEN ROISelector.__init__() attempts to bind mouse events to canvas THEN the canvas.winfo_exists() returns False and binding fails

1.3 WHEN canvas widget is not fully initialized before ROISelector creation THEN the widget path becomes invalid between button click and ROISelector instantiation

#### Expected Behavior (Correct)

2.1 WHEN user clicks "Select Recto ROI" button THEN the system SHALL validate canvas widget existence before creating ROISelector

2.2 WHEN ROISelector.__init__() is called THEN the system SHALL check canvas.winfo_exists() and raise a clear error if canvas is invalid

2.3 WHEN canvas binding operations fail THEN the system SHALL catch exceptions and provide meaningful error messages to the user

2.4 WHEN ROISelector is created THEN the system SHALL ensure canvas widget is fully rendered and accessible before binding mouse events

#### Unchanged Behavior (Regression Prevention)

3.1 WHEN canvas widget is valid and properly initialized THEN the system SHALL CONTINUE TO bind mouse events successfully

3.2 WHEN user drags mouse on canvas after successful binding THEN the system SHALL CONTINUE TO draw ROI rectangles correctly

3.3 WHEN ROI selection completes successfully THEN the system SHALL CONTINUE TO trigger callbacks with correct ROI coordinates

---

### Bug 2: ROI State Conflict / Overlap Drawing

#### Current Behavior (Defect)

1.1 WHEN user draws ROI on canvas THEN the callback is not triggered immediately and ROI appears invisible

1.2 WHEN user switches from "Select Recto ROI" to "Select Verso ROI" button THEN the previous ROI suddenly appears on canvas

1.3 WHEN multiple ROISelector instances are created sequentially THEN canvas bindings conflict and cause overlapping drawings

1.4 WHEN ROISelector.unbind() is called THEN canvas bindings are not completely removed and state is not properly reset

#### Expected Behavior (Correct)

2.1 WHEN user completes drawing ROI (mouse up) THEN the system SHALL immediately trigger the callback with ROI coordinates

2.2 WHEN user clicks a new ROI selection button THEN the system SHALL properly clean up the previous ROISelector instance before creating a new one

2.3 WHEN ROISelector.unbind() is called THEN the system SHALL completely remove all canvas event bindings (<ButtonPress-1>, <B1-Motion>, <ButtonRelease-1>)

2.4 WHEN a new ROISelector is created THEN the system SHALL reset all state variables (start_x, start_y, rect_id, current_roi) to prevent conflicts

2.5 WHEN ROI selection completes THEN the system SHALL display the ROI rectangle immediately without requiring button switching

#### Unchanged Behavior (Regression Prevention)

3.1 WHEN user draws ROI with valid mouse gestures THEN the system SHALL CONTINUE TO calculate correct ROI coordinates adjusted for display scale

3.2 WHEN ROI callback is triggered THEN the system SHALL CONTINUE TO pass ROI object with correct x, y, width, height values

3.3 WHEN user selects minimum size ROI (>10x10 pixels) THEN the system SHALL CONTINUE TO accept and process the ROI

---

### Bug 3: OCR Incomplete Text Extraction

#### Current Behavior (Defect)

1.1 WHEN OCR processes a correctly drawn ROI with multi-line text THEN the system extracts incomplete text missing some characters

1.2 WHEN Tesseract uses `--psm 7` (single line mode) on multi-line label text THEN character recognition accuracy is reduced

1.3 WHEN preprocessing uses current Gaussian blur and CLAHE parameters THEN some text characters are not detected by OCR

#### Expected Behavior (Correct)

2.1 WHEN OCR processes a correctly drawn ROI with multi-line text THEN the system SHALL extract 100% of visible text characters

2.2 WHEN label contains multi-line text THEN the system SHALL use appropriate Tesseract PSM mode (e.g., `--psm 6` for uniform block or `--psm 3` for automatic page segmentation)

2.3 WHEN preprocessing parameters are adjusted THEN the system SHALL optimize Gaussian blur kernel size and CLAHE clip limit for maximum text detection

2.4 WHEN ROI coordinates are calculated THEN the system SHALL ensure no text is cropped at ROI boundaries

#### Unchanged Behavior (Regression Prevention)

3.1 WHEN OCR processes single-line text with current settings THEN the system SHALL CONTINUE TO extract text with high accuracy

3.2 WHEN OCR processing completes THEN the system SHALL CONTINUE TO return results within performance target (<400ms per image)

3.3 WHEN text similarity calculation is performed THEN the system SHALL CONTINUE TO use normalized Levenshtein distance algorithm

3.4 WHEN preprocessing is applied to clean label images THEN the system SHALL CONTINUE TO produce binary images suitable for OCR

---

## Bug Condition Methodology

### Bug 1: Canvas Widget Lifecycle Error

**Bug Condition Function**:
```pascal
FUNCTION isBugCondition_CanvasLifecycle(X)
  INPUT: X of type CanvasCreationContext
  OUTPUT: boolean
  
  // Returns true when canvas widget is invalid or not fully initialized
  RETURN (NOT X.canvas.winfo_exists()) OR (X.canvas_not_fully_rendered)
END FUNCTION
```

**Property Specification - Fix Checking**:
```pascal
// Property: Canvas Validation Before Binding
FOR ALL X WHERE isBugCondition_CanvasLifecycle(X) DO
  result ← ROISelector.__init__'(X.canvas, X.image, X.callback)
  ASSERT (result.raises_clear_error) AND (no_crash)
END FOR
```

**Preservation Goal**:
```pascal
// Property: Valid Canvas Continues to Work
FOR ALL X WHERE NOT isBugCondition_CanvasLifecycle(X) DO
  ASSERT ROISelector.__init__(X) = ROISelector.__init__'(X)
END FOR
```

---

### Bug 2: ROI State Conflict

**Bug Condition Function**:
```pascal
FUNCTION isBugCondition_ROIStateConflict(X)
  INPUT: X of type ROISelectorSequence
  OUTPUT: boolean
  
  // Returns true when creating new ROISelector without proper cleanup
  RETURN (X.previous_selector_exists) AND (NOT X.previous_selector_unbound)
END FUNCTION
```

**Property Specification - Fix Checking**:
```pascal
// Property: Proper State Cleanup Between Selections
FOR ALL X WHERE isBugCondition_ROIStateConflict(X) DO
  result ← create_new_ROISelector'(X)
  ASSERT (X.previous_bindings_removed) AND 
         (X.state_reset) AND 
         (result.callback_triggers_immediately)
END FOR
```

**Preservation Goal**:
```pascal
// Property: Single ROISelector Continues to Work
FOR ALL X WHERE NOT isBugCondition_ROIStateConflict(X) DO
  ASSERT create_ROISelector(X) = create_ROISelector'(X)
END FOR
```

---

### Bug 3: OCR Incomplete Text Extraction

**Bug Condition Function**:
```pascal
FUNCTION isBugCondition_OCRIncomplete(X)
  INPUT: X of type OCRInput
  OUTPUT: boolean
  
  // Returns true when text is multi-line or requires different PSM mode
  RETURN (X.text_is_multiline) OR (X.current_psm_mode_inappropriate)
END FUNCTION
```

**Property Specification - Fix Checking**:
```pascal
// Property: Complete Text Extraction
FOR ALL X WHERE isBugCondition_OCRIncomplete(X) DO
  result ← extract_text'(X.image, X.roi)
  ASSERT (result.character_coverage >= 0.95) AND 
         (result.processing_time < 400ms)
END FOR
```

**Preservation Goal**:
```pascal
// Property: Single-Line OCR Continues to Work
FOR ALL X WHERE NOT isBugCondition_OCRIncomplete(X) DO
  ASSERT extract_text(X) = extract_text'(X)
END FOR
```

---

## Counterexamples

### Bug 1: Canvas Widget Lifecycle Error
**Concrete Example**:
```python
# Buggy input that triggers crash
canvas = tk.Canvas(parent)
# Canvas not yet rendered (winfo_exists() returns False)
roi_selector = ROISelector(canvas, image, callback)  # ❌ CRASHES
```

**Expected After Fix**:
```python
# Fixed version validates canvas first
canvas = tk.Canvas(parent)
try:
    roi_selector = ROISelector(canvas, image, callback)
except ValueError as e:
    # Clear error message: "Canvas widget is invalid or destroyed"
    show_error_to_user(e)  # ✅ NO CRASH
```

---

### Bug 2: ROI State Conflict
**Concrete Example**:
```python
# Buggy sequence that causes overlap
roi_selector_1 = ROISelector(canvas, image, callback_recto)
# User draws ROI but callback not triggered
# User clicks "Select Verso ROI"
roi_selector_2 = ROISelector(canvas, image, callback_verso)
# Now previous ROI suddenly appears (overlap)  # ❌ BROKEN UX
```

**Expected After Fix**:
```python
# Fixed version with proper cleanup
roi_selector_1 = ROISelector(canvas, image, callback_recto)
# User draws ROI → callback triggers immediately  # ✅
# User clicks "Select Verso ROI"
roi_selector_1.unbind()  # Properly clean up
roi_selector_2 = ROISelector(canvas, image, callback_verso)
# No overlap, clean state  # ✅
```

---

### Bug 3: OCR Incomplete Text Extraction
**Concrete Example**:
```python
# Buggy OCR with PSM 7 on multi-line text
config = "--psm 7 --oem 3"  # Single line mode
result = tesseract.extract_text(multiline_label_image)
# result.full_text = "MADE IN" (missing "VIETNAM" on second line)  # ❌
```

**Expected After Fix**:
```python
# Fixed OCR with appropriate PSM mode
config = "--psm 6 --oem 3"  # Uniform block mode
result = tesseract.extract_text(multiline_label_image)
# result.full_text = "MADE IN VIETNAM" (complete text)  # ✅
```

---

## Summary

This bugfix addresses 3 critical issues in the Template Management Dialog:

1. **Canvas Widget Lifecycle Error**: Prevents crashes by validating canvas before binding events
2. **ROI State Conflict**: Ensures proper cleanup and immediate callback triggering for smooth UX
3. **OCR Incomplete Text Extraction**: Improves text recognition accuracy by using appropriate Tesseract configuration

All fixes maintain backward compatibility with existing functionality while resolving the blocking issues.

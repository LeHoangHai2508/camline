# Template Dialog ROI Selector Crash Fix - Bugfix Design

## Overview

The Template Management Dialog crashes when users attempt to select ROI regions after uploading an image. The crash occurs in the `ROISelector` class when it attempts to bind mouse events to a canvas widget that has an invalid Tkinter path name. The root cause is that a new `ROISelector` instance is created each time a ROI selection button is clicked, but the previous instance's canvas bindings are not properly cleaned up, and the canvas widget reference may become stale or invalid between button clicks.

The fix will ensure that:
1. Canvas widget validity is verified before binding events
2. Previous ROI selector instances are properly cleaned up before creating new ones
3. Canvas bindings are managed safely with proper error handling
4. The ROI selection workflow continues to work exactly as before for valid inputs

## Glossary

- **Bug_Condition (C)**: The condition that triggers the crash - when ROISelector attempts to bind mouse events to a canvas with an invalid Tkinter widget path
- **Property (P)**: The desired behavior - ROISelector should successfully bind to a valid canvas and enable interactive ROI selection without crashing
- **Preservation**: All existing ROI selection, image display, processing, and saving functionality must remain unchanged
- **ROISelector**: The class in `src/presentation_layer/template_dialog.py` (lines 30-113) that handles interactive rectangular region selection via mouse events
- **image_canvas**: The `tk.Canvas` widget in `TemplateManagementDialog` that displays the uploaded image and receives mouse events for ROI selection
- **Canvas Binding**: Tkinter event binding that connects mouse events (`<ButtonPress-1>`, `<B1-Motion>`, `<ButtonRelease-1>`) to handler methods
- **Widget Path**: Tkinter's internal string identifier for widgets (e.g., `.!toplevel.!frame.!frame.!canvas`)
- **TclError**: Exception raised by Tkinter when operations are attempted on invalid or destroyed widgets

## Bug Details

### Bug Condition

The bug manifests when a user clicks any of the three ROI selection buttons (Recto, Verso, or Washing Symbols) after uploading an image. The `ROISelector.__init__()` method attempts to bind mouse events to the canvas widget, but the canvas widget path is invalid, causing Tkinter to raise a `TclError` exception that crashes the dialog.

**Formal Specification:**
```
FUNCTION isBugCondition(input)
  INPUT: input of type ROISelectorCreationEvent
  OUTPUT: boolean
  
  RETURN input.canvas IS NOT NULL
         AND input.canvas.winfo_exists() == False
         OR input.canvas._w IS INVALID_WIDGET_PATH
         AND input.action == "bind_mouse_events"
END FUNCTION
```

### Examples

- **Example 1**: User uploads `label.jpg`, clicks "Select Recto ROI (Side 1)" → System crashes with `_tkinter.TclError: bad window path name ".!toplevel.!frame.!frame.!canvas"` at line 63
- **Example 2**: User uploads `label.png`, clicks "Select Verso ROI (Side 2)" → System crashes with `_tkinter.TclError: bad window path name ".!toplevel.!frame.!frame.!canvas"` at line 64
- **Example 3**: User uploads `label.jpg`, successfully selects Recto ROI, then clicks "Select Verso ROI (Side 2)" → System crashes because previous ROISelector instance still holds canvas bindings
- **Edge Case**: User uploads image, resizes dialog window, clicks "Select Recto ROI" → System should handle canvas geometry changes gracefully without crashing

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- Image upload and display functionality must continue to work exactly as before
- ROI selection workflow (click button → drag on canvas → see red rectangle → release to confirm) must remain unchanged
- ROI coordinate calculation with display_scale adjustment must remain unchanged
- Processing workflow (crop, rotate, OCR) must remain unchanged
- Save to database functionality must remain unchanged
- All UI elements, button states, and status updates must remain unchanged
- Canvas display scaling and image centering must remain unchanged

**Scope:**
All inputs that do NOT involve creating a new ROISelector instance should be completely unaffected by this fix. This includes:
- Image upload and display operations
- Canvas rendering and image scaling
- ROI processing (crop, rotate, OCR)
- Database save operations
- All other button clicks and UI interactions

## Hypothesized Root Cause

Based on the bug description and code analysis, the most likely issues are:

1. **Stale Canvas Reference**: The canvas widget reference passed to `ROISelector.__init__()` may be stale or invalid
   - The canvas is created in `_create_image_panel()` and stored as `self.image_canvas`
   - Between button clicks, the canvas widget path may change or become invalid
   - Tkinter widget paths can change when widgets are destroyed and recreated

2. **Missing Canvas Validation**: The `ROISelector.__init__()` method does not verify that the canvas widget is valid before attempting to bind events
   - Line 63-65 directly call `self.canvas.bind()` without checking `canvas.winfo_exists()`
   - No try-except block to catch `TclError` exceptions

3. **Improper Cleanup of Previous ROISelector**: Each button click creates a new `ROISelector` instance, but previous instances are not properly cleaned up
   - Lines 424, 445, 466 create new `ROISelector` instances: `self.roi_selector = ROISelector(...)`
   - Previous instance's canvas bindings may still be active
   - Multiple overlapping bindings could cause conflicts

4. **Canvas Widget Lifecycle Issues**: The canvas widget may be destroyed or recreated during dialog operations
   - Canvas is created once in `_create_image_panel()`
   - If canvas is destroyed (e.g., during window resize or layout changes), the reference becomes invalid
   - No mechanism to detect or handle canvas destruction

## Correctness Properties

Property 1: Bug Condition - ROISelector Canvas Binding Safety

_For any_ ROISelector creation event where the canvas widget is provided, the ROISelector initialization SHALL verify that the canvas widget exists and is valid (using `winfo_exists()`) before attempting to bind mouse events, and SHALL raise a clear error message if the canvas is invalid, preventing the `TclError` crash.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5**

Property 2: Preservation - ROI Selection Workflow Behavior

_For any_ ROI selection operation where the canvas widget is valid and ROISelector is successfully created, the fixed code SHALL produce exactly the same behavior as the original code, preserving the interactive drag-to-select workflow, red rectangle visualization, coordinate calculation with display_scale adjustment, and callback invocation.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10**

## Fix Implementation

### Changes Required

Assuming our root cause analysis is correct:

**File**: `src/presentation_layer/template_dialog.py`

**Class**: `ROISelector`

**Specific Changes**:

1. **Add Canvas Validation in `__init__()`**: Verify canvas widget exists before binding events
   - Add `if not canvas.winfo_exists():` check at the start of `__init__()`
   - Raise `ValueError` with clear message if canvas is invalid
   - This prevents the `TclError` from occurring

2. **Add Error Handling for Canvas Binding**: Wrap canvas.bind() calls in try-except block
   - Catch `TclError` exceptions during binding
   - Log the error and raise a more informative exception
   - Prevents silent failures

3. **Add Cleanup Method to ROISelector**: Create `unbind()` method to remove canvas bindings
   - Unbind all three mouse events: `<ButtonPress-1>`, `<B1-Motion>`, `<ButtonRelease-1>`
   - Call this method before creating a new ROISelector instance
   - Prevents overlapping bindings

4. **Clean Up Previous ROISelector Before Creating New One**: In `TemplateManagementDialog`
   - Check if `self.roi_selector` exists before creating new instance
   - Call `self.roi_selector.unbind()` if it exists
   - Then create new instance
   - Ensures only one active ROISelector at a time

5. **Add Canvas Existence Check in Button Handlers**: Before creating ROISelector
   - Verify `self.image_canvas.winfo_exists()` in `_on_select_recto_roi()`, `_on_select_verso_roi()`, `_on_select_washing_roi()`
   - Show error message if canvas is invalid
   - Prevents attempting to create ROISelector with invalid canvas

## Testing Strategy

### Validation Approach

The testing strategy follows a two-phase approach: first, surface counterexamples that demonstrate the bug on unfixed code, then verify the fix works correctly and preserves existing behavior.

### Exploratory Bug Condition Checking

**Goal**: Surface counterexamples that demonstrate the bug BEFORE implementing the fix. Confirm or refute the root cause analysis. If we refute, we will need to re-hypothesize.

**Test Plan**: Write tests that simulate the ROI selection button click workflow with various canvas states. Run these tests on the UNFIXED code to observe failures and understand the root cause.

**Test Cases**:
1. **Basic ROI Selection Test**: Upload image, click "Select Recto ROI" → Expect crash with `TclError: bad window path name` (will fail on unfixed code)
2. **Sequential ROI Selection Test**: Upload image, click "Select Recto ROI", then click "Select Verso ROI" → Expect crash on second click (will fail on unfixed code)
3. **Canvas State Test**: Create ROISelector with destroyed canvas widget → Expect crash (will fail on unfixed code)
4. **Multiple ROISelector Test**: Create multiple ROISelector instances without cleanup → Expect binding conflicts (may fail on unfixed code)

**Expected Counterexamples**:
- `TclError` exceptions when binding to invalid canvas
- Possible causes: stale canvas reference, missing validation, improper cleanup, canvas lifecycle issues

### Fix Checking

**Goal**: Verify that for all inputs where the bug condition holds, the fixed function produces the expected behavior.

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition(input) DO
  result := ROISelector.__init___fixed(input.canvas, input.image, input.callback)
  ASSERT result.error_handled == True
  ASSERT result.user_notified == True
  ASSERT result.no_crash == True
END FOR
```

### Preservation Checking

**Goal**: Verify that for all inputs where the bug condition does NOT hold, the fixed function produces the same result as the original function.

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition(input) DO
  ASSERT ROISelector.__init___original(input) = ROISelector.__init___fixed(input)
  ASSERT mouse_binding_behavior_original = mouse_binding_behavior_fixed
  ASSERT roi_selection_workflow_original = roi_selection_workflow_fixed
END FOR
```

**Testing Approach**: Property-based testing is recommended for preservation checking because:
- It generates many test cases automatically across the input domain
- It catches edge cases that manual unit tests might miss
- It provides strong guarantees that behavior is unchanged for all non-buggy inputs

**Test Plan**: Observe behavior on UNFIXED code first for valid canvas operations, then write property-based tests capturing that behavior.

**Test Cases**:
1. **Valid Canvas ROI Selection**: Observe that ROI selection works correctly on unfixed code with valid canvas, then write test to verify this continues after fix
2. **Mouse Event Handling**: Observe that mouse down/drag/up events work correctly on unfixed code, then write test to verify this continues after fix
3. **ROI Coordinate Calculation**: Observe that ROI coordinates are calculated correctly with display_scale on unfixed code, then write test to verify this continues after fix
4. **Callback Invocation**: Observe that callback is invoked with correct ROI on unfixed code, then write test to verify this continues after fix

### Unit Tests

- Test `ROISelector.__init__()` with valid canvas widget (should succeed)
- Test `ROISelector.__init__()` with invalid canvas widget (should raise clear error)
- Test `ROISelector.unbind()` removes all canvas bindings
- Test multiple ROISelector instances with proper cleanup (should not conflict)
- Test canvas validation in button handlers (should show error message for invalid canvas)
- Test ROI selection workflow with valid canvas (should work exactly as before)

### Property-Based Tests

- Generate random canvas states (valid/invalid) and verify ROISelector handles them correctly
- Generate random ROI selection sequences and verify no crashes occur
- Generate random image sizes and canvas scales and verify ROI coordinates are calculated correctly
- Test that all valid ROI selections produce the same results before and after fix

### Integration Tests

- Test full template creation workflow: upload image → select Recto ROI → select Verso ROI → process → save
- Test ROI selection with window resizing and canvas geometry changes
- Test ROI selection with different image sizes and aspect ratios
- Test error recovery: attempt invalid ROI selection, then successfully select valid ROI

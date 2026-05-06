# Bug Condition Exploration Results

## Test Execution Summary

**Date**: Task 1 Execution
**Status**: Bug Confirmed - Tests demonstrate the bug exists on unfixed code
**Test File**: `tests/unit/test_roi_selector_crash.py`

## Counterexamples Found

### Test Case 1: Recto ROI Selection with Invalid Canvas
**Status**: ✓ Bug Confirmed
**Exception**: `TclError: bad window path name ".!canvas"`
**Canvas State**: `canvas.winfo_exists() = False`
**Description**: When attempting to create ROISelector with a destroyed canvas (simulating the "Select Recto ROI" button click), the system raises TclError during canvas.bind() operation.

### Test Case 2: Verso ROI Selection with Invalid Canvas
**Status**: ✓ Bug Confirmed
**Exception**: `TclError: bad window path name ".!canvas"`
**Canvas State**: `canvas.winfo_exists() = False`
**Description**: When attempting to create ROISelector with a destroyed canvas (simulating the "Select Verso ROI" button click), the system raises TclError during canvas.bind() operation.

### Test Case 3: Direct ROISelector Creation with Destroyed Canvas
**Status**: ✓ Bug Confirmed
**Exception**: `TclError: bad window path name ".!canvas"`
**Canvas State**: `canvas.winfo_exists() = False`
**Description**: Direct instantiation of ROISelector with a destroyed canvas widget raises TclError. The canvas.winfo_exists() check correctly identifies the canvas as destroyed (returns 0/False), but ROISelector.__init__() does not perform this check before attempting to bind events.

### Test Case 4: Sequential ROI Selections
**Status**: ✓ Bug Confirmed
**Exception**: `TclError: bad window path name ".!canvas"`
**Canvas State**: First selector succeeds, second fails when canvas is destroyed
**Description**: First ROISelector creation succeeds with valid canvas. When canvas is destroyed and second ROISelector is created, TclError is raised. This confirms the bug occurs when canvas becomes invalid between ROI selections.

### Test Case 5: Canvas Existence Check Validation
**Status**: ✓ Verified
**Observation**: `canvas.winfo_exists()` correctly returns `True` for valid canvas and `False` for destroyed canvas
**Description**: The winfo_exists() method can reliably detect destroyed canvas widgets and can be used as a validation check before binding events.

### Test Case 6: Valid Canvas Baseline
**Status**: ✓ Passed
**Description**: ROISelector creation succeeds with a valid canvas widget. All attributes are initialized correctly (canvas, image, callback, current_roi, start_x, start_y, rect_id). This confirms the baseline behavior works correctly when canvas is valid.

## Root Cause Analysis

### Confirmed Root Causes

1. **Missing Canvas Validation** ✓ CONFIRMED
   - ROISelector.__init__() does NOT check canvas.winfo_exists() before binding events
   - The canvas.bind() calls at lines 63-65 are executed without validation
   - When canvas is destroyed/invalid, bind() raises TclError

2. **No Error Handling for Canvas Binding** ✓ CONFIRMED
   - No try-except block around canvas.bind() calls
   - TclError propagates directly to caller, causing crash
   - No graceful error handling or user-friendly error messages

3. **Canvas Widget Path Becomes Invalid** ✓ CONFIRMED
   - Canvas widget path (e.g., ".!canvas") becomes invalid when canvas is destroyed
   - winfo_exists() correctly detects this condition
   - But ROISelector does not check this before attempting to bind

### Hypotheses Status

1. **Stale Canvas Reference** - PARTIALLY CONFIRMED
   - Canvas reference itself is not stale (object still exists)
   - But the underlying Tkinter widget path becomes invalid when destroyed
   - The Python object reference remains, but winfo_exists() returns False

2. **Missing Canvas Validation** - ✓ CONFIRMED (see above)

3. **Improper Cleanup of Previous ROISelector** - NOT DIRECTLY TESTED
   - Test Case 4 shows sequential selections work if canvas remains valid
   - Bug occurs when canvas is destroyed, not from overlapping bindings
   - However, cleanup is still needed as a best practice

4. **Canvas Widget Lifecycle Issues** - ✓ CONFIRMED
   - Canvas can be destroyed between button clicks
   - No mechanism to detect or handle canvas destruction
   - ROISelector assumes canvas is always valid

## Exact Error Messages Recorded

```
TclError: bad window path name ".!canvas"
```

This error occurs at line 63, 64, or 65 in `src/presentation_layer/template_dialog.py` when:
```python
self.canvas.bind("<ButtonPress-1>", self._on_mouse_down)
self.canvas.bind("<B1-Motion>", self._on_mouse_drag)
self.canvas.bind("<ButtonRelease-1>", self._on_mouse_up)
```

## Canvas Widget Path States

- **Valid Canvas**: `canvas.winfo_exists() = True` (returns 1)
- **Destroyed Canvas**: `canvas.winfo_exists() = False` (returns 0)
- **Widget Path**: Changes to invalid state when canvas is destroyed
- **Python Object**: Remains accessible even after destruction, but operations fail

## When Canvas Becomes Invalid

Based on test results:
- **First Click**: If canvas is valid, ROISelector creation succeeds
- **Subsequent Clicks**: If canvas is destroyed between clicks, ROISelector creation fails
- **Timing**: Canvas becomes invalid immediately after canvas.destroy() is called
- **Detection**: winfo_exists() immediately reflects the destroyed state

## Recommended Fix Strategy

Based on the confirmed root causes:

1. **Add Canvas Validation in ROISelector.__init__()**
   - Check `if not canvas.winfo_exists():` at the start of __init__()
   - Raise ValueError with clear message before attempting to bind
   - This prevents TclError from occurring

2. **Add Error Handling for Canvas Binding**
   - Wrap canvas.bind() calls in try-except block
   - Catch TclError and raise informative exception
   - Provides better error messages if binding fails

3. **Add Canvas Existence Check in Button Handlers**
   - Verify canvas.winfo_exists() before creating ROISelector
   - Show error message to user if canvas is invalid
   - Prevents attempting to create ROISelector with invalid canvas

4. **Add Cleanup Method (Best Practice)**
   - Create unbind() method to remove canvas bindings
   - Call before creating new ROISelector instance
   - Ensures only one active ROISelector at a time

## Test Results Summary

- **Total Tests**: 6
- **Tests Passed**: 6 (all tests correctly catch the expected exceptions)
- **Bug Confirmed**: Yes - TclError is raised on unfixed code
- **Expected Behavior After Fix**: ValueError with clear message instead of TclError

## Conclusion

The bug exploration tests successfully confirm that the bug exists on unfixed code. The root cause is clearly identified: ROISelector.__init__() does not validate canvas existence before binding events, causing TclError when canvas is destroyed or invalid. The fix strategy is well-defined and should address all confirmed root causes.

**Next Steps**: Proceed to Task 2 (Write preservation property tests) to capture baseline behavior before implementing the fix.

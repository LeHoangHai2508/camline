# Implementation Plan

- [x] 1. Write bug condition exploration test
  - **Property 1: Bug Condition** - ROISelector Canvas Binding Crash
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: For deterministic bugs, scope the property to the concrete failing case(s) to ensure reproducibility
  - Test implementation details from Bug Condition in design:
    - Create test that simulates ROI selection button click workflow
    - Test case 1: Upload image, click "Select Recto ROI" → Expect crash with `TclError: bad window path name`
    - Test case 2: Upload image, click "Select Verso ROI" → Expect crash with `TclError: bad window path name`
    - Test case 3: Create ROISelector with destroyed/invalid canvas widget → Expect crash
    - Test case 4: Sequential ROI selections (Recto then Verso) → Expect crash on second click
  - The test assertions should match the Expected Behavior Properties from design:
    - Assert that ROISelector initialization should verify canvas.winfo_exists() before binding
    - Assert that canvas binding should not raise TclError
    - Assert that error should be handled gracefully with clear message
  - Run test on UNFIXED code
  - **EXPECTED OUTCOME**: Test FAILS (this is correct - it proves the bug exists)
  - Document counterexamples found to understand root cause:
    - Record exact TclError messages
    - Record canvas widget path states
    - Record when canvas becomes invalid (first click vs subsequent clicks)
    - Confirm or refute hypothesized root causes (stale canvas, missing validation, improper cleanup, lifecycle issues)
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

- [x] 2. Write preservation property tests (BEFORE implementing fix)
  - **Property 2: Preservation** - ROI Selection Workflow Behavior
  - **IMPORTANT**: Follow observation-first methodology
  - Observe behavior on UNFIXED code for non-buggy inputs (valid canvas operations):
    - Test valid canvas ROI selection workflow (when canvas is valid and ROISelector is created successfully)
    - Test mouse event handling (down/drag/up sequence)
    - Test ROI coordinate calculation with display_scale adjustment
    - Test callback invocation with correct ROI data
    - Test red rectangle visualization during drag
    - Test minimum size validation (10x10 pixels)
  - Write property-based tests capturing observed behavior patterns from Preservation Requirements:
    - Property: For all valid canvas widgets and valid mouse drag sequences, ROI selection produces correct coordinates
    - Property: For all valid ROI selections, callback is invoked with ROI adjusted by display_scale
    - Property: For all mouse drag sequences, red rectangle is drawn and updated correctly
    - Property: For all ROI selections smaller than 10x10, selection is rejected
  - Property-based testing generates many test cases for stronger guarantees
  - Run tests on UNFIXED code (with valid canvas only - avoid triggering the bug)
  - **EXPECTED OUTCOME**: Tests PASS (this confirms baseline behavior to preserve)
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10_

- [x] 3. Fix for Template Dialog ROI Selector crash

  - [x] 3.1 Add canvas validation in ROISelector.__init__()
    - Add canvas existence check at start of `__init__()` method (before line 63)
    - Check `if not canvas.winfo_exists():`
    - Raise `ValueError` with clear message: "Canvas widget is invalid or destroyed. Cannot create ROISelector."
    - This prevents TclError from occurring by catching invalid canvas early
    - _Bug_Condition: isBugCondition(input) where input.canvas.winfo_exists() == False OR input.canvas._w IS INVALID_WIDGET_PATH_
    - _Expected_Behavior: ROISelector SHALL verify canvas widget exists before binding events (Property 1)_
    - _Preservation: All valid canvas operations SHALL continue to work exactly as before (Property 2)_
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

  - [x] 3.2 Add error handling for canvas binding operations
    - Wrap canvas.bind() calls (lines 63-65) in try-except block
    - Catch `TclError` exceptions during binding
    - Log the error with logger.error()
    - Raise informative exception: "Failed to bind mouse events to canvas: {error_message}"
    - This provides better error messages if binding fails for any reason
    - _Bug_Condition: isBugCondition(input) where input.action == "bind_mouse_events" AND binding fails_
    - _Expected_Behavior: System SHALL handle binding errors gracefully (Property 1)_
    - _Preservation: All valid canvas operations SHALL continue to work exactly as before (Property 2)_
    - _Requirements: 2.4, 2.5_

  - [x] 3.3 Add cleanup method to ROISelector class
    - Create new method `unbind()` in ROISelector class
    - Unbind all three mouse events: `<ButtonPress-1>`, `<B1-Motion>`, `<ButtonRelease-1>`
    - Use try-except to handle cases where canvas is already destroyed
    - This allows proper cleanup of event bindings before creating new ROISelector
    - _Bug_Condition: isBugCondition(input) where previous ROISelector instance still has active bindings_
    - _Expected_Behavior: System SHALL clean up previous bindings before creating new ROISelector (Property 1)_
    - _Preservation: All valid canvas operations SHALL continue to work exactly as before (Property 2)_
    - _Requirements: 2.1, 2.2, 2.3_

  - [x] 3.4 Clean up previous ROISelector before creating new one
    - In `_on_select_recto_roi()`, `_on_select_verso_roi()`, `_on_select_washing_roi()` methods
    - Before creating new ROISelector instance, check if `hasattr(self, 'roi_selector') and self.roi_selector is not None`
    - If previous instance exists, call `self.roi_selector.unbind()`
    - Then create new instance: `self.roi_selector = ROISelector(...)`
    - This ensures only one active ROISelector at a time
    - _Bug_Condition: isBugCondition(input) where multiple ROISelector instances exist simultaneously_
    - _Expected_Behavior: System SHALL maintain only one active ROISelector instance (Property 1)_
    - _Preservation: All valid canvas operations SHALL continue to work exactly as before (Property 2)_
    - _Requirements: 2.1, 2.2, 2.3_

  - [x] 3.5 Add canvas existence check in button handlers
    - In `_on_select_recto_roi()`, `_on_select_verso_roi()`, `_on_select_washing_roi()` methods
    - Before creating ROISelector, verify `self.image_canvas.winfo_exists()`
    - If canvas is invalid, show error message: `messagebox.showerror("Error", "Canvas is not available. Please try uploading the image again.")`
    - Return early without creating ROISelector
    - This prevents attempting to create ROISelector with invalid canvas
    - _Bug_Condition: isBugCondition(input) where canvas widget is invalid when button is clicked_
    - _Expected_Behavior: System SHALL verify canvas validity before creating ROISelector (Property 1)_
    - _Preservation: All valid canvas operations SHALL continue to work exactly as before (Property 2)_
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

  - [x] 3.6 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - ROISelector Canvas Binding Safety
    - **IMPORTANT**: Re-run the SAME test from task 1 - do NOT write a new test
    - The test from task 1 encodes the expected behavior
    - When this test passes, it confirms the expected behavior is satisfied
    - Run bug condition exploration test from step 1
    - **EXPECTED OUTCOME**: Test PASSES (confirms bug is fixed)
    - Verify all test cases now pass:
      - Test case 1: Upload image, click "Select Recto ROI" → No crash, ROISelector created successfully
      - Test case 2: Upload image, click "Select Verso ROI" → No crash, ROISelector created successfully
      - Test case 3: Create ROISelector with destroyed/invalid canvas → Clear error message, no crash
      - Test case 4: Sequential ROI selections → Both succeed without crash
    - _Requirements: Expected Behavior Properties from design (2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8)_

  - [x] 3.7 Verify preservation tests still pass
    - **Property 2: Preservation** - ROI Selection Workflow Behavior
    - **IMPORTANT**: Re-run the SAME tests from task 2 - do NOT write new tests
    - Run preservation property tests from step 2
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Verify all preservation properties still hold:
      - Valid canvas ROI selection workflow works exactly as before
      - Mouse event handling (down/drag/up) works exactly as before
      - ROI coordinate calculation with display_scale works exactly as before
      - Callback invocation with correct ROI data works exactly as before
      - Red rectangle visualization works exactly as before
      - Minimum size validation (10x10) works exactly as before
    - Confirm all tests still pass after fix (no regressions)
    - _Requirements: Preservation Requirements from design (3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10)_

- [x] 4. Checkpoint - Ensure all tests pass
  - Run all unit tests for ROISelector class
  - Run all property-based tests for ROI selection workflow
  - Run integration tests for full template creation workflow:
    - Upload image → Select Recto ROI → Select Verso ROI → Process → Save
    - Upload image → Select Recto ROI → Select Verso ROI → Select Washing ROI → Process → Save
    - Upload image → Attempt invalid ROI selection → Recover and select valid ROI
  - Verify no crashes occur in any scenario
  - Verify all existing functionality works exactly as before
  - Ensure all tests pass, ask the user if questions arise

- [x] 5. Write bug condition exploration test for ROI coordinate offset
  - **Property 3: Bug Condition** - ROI Coordinate Offset Mismatch
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the coordinate offset bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the coordinate offset bug exists
  - **Scoped PBT Approach**: Scope the property to concrete failing cases with centered images
  - Test implementation details from Bug Condition:
    - Create test that simulates ROI selection on a centered image (using anchor=tk.CENTER)
    - Test case 1: Draw ROI of 202px width on canvas → After crop, verify image size matches drawn size (not 27px)
    - Test case 2: Draw ROI at canvas coordinates (x1, y1, x2, y2) → Verify cropped region matches actual image region
    - Test case 3: With image centered on 800x600 canvas, draw ROI → Verify crop coordinates account for offset
  - The test assertions should match the Expected Behavior:
    - Assert that ROI coordinates should be adjusted by image offset (top-left corner position)
    - Assert that cropped image dimensions should match the drawn ROI dimensions
    - Assert that event.x and event.y should be adjusted by subtracting image_offset_x and image_offset_y
  - Run test on UNFIXED code
  - **EXPECTED OUTCOME**: Test FAILS (this is correct - it proves the coordinate offset bug exists)
  - Document counterexamples found to understand root cause:
    - Record drawn ROI dimensions vs actual cropped dimensions
    - Record canvas coordinates vs image coordinates
    - Record image offset values (calculated from canvas center positioning)
    - Confirm that coordinates are not adjusted for image offset in current code
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: New bug - ROI coordinate offset mismatch_

- [ ] 6. Write preservation property tests for ROI coordinate calculation (BEFORE implementing fix)
  - **Property 4: Preservation** - ROI Coordinate Calculation Behavior
  - **IMPORTANT**: Follow observation-first methodology
  - Observe behavior on UNFIXED code for cases where image fills entire canvas (no offset):
    - Test ROI selection when image scale = 1.0 and fills canvas completely
    - Test ROI coordinate calculation when image_offset_x = 0 and image_offset_y = 0
    - Test display_scale adjustment behavior (existing functionality)
    - Test callback invocation with ROI data
  - Write property-based tests capturing observed behavior patterns:
    - Property: For all ROI selections where image fills canvas (no offset), coordinates are calculated correctly
    - Property: For all ROI selections, display_scale adjustment continues to work as before
    - Property: For all ROI selections, callback receives correct ROI data structure
  - Property-based testing generates many test cases for stronger guarantees
  - Run tests on UNFIXED code (with full-canvas images only - avoid triggering the offset bug)
  - **EXPECTED OUTCOME**: Tests PASS (this confirms baseline behavior to preserve)
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: Preserve existing ROI calculation behavior for full-canvas images_

- [-] 7. Fix for ROI coordinate offset calculation

  - [x] 7.1 Add image_offset_x and image_offset_y parameters to ROISelector.__init__
    - Add two new parameters to `ROISelector.__init__()`: `image_offset_x=0` and `image_offset_y=0` (with default values)
    - Store as instance variables: `self.image_offset_x = image_offset_x` and `self.image_offset_y = image_offset_y`
    - Update docstring to document the new parameters
    - This allows ROISelector to know where the image is positioned on the canvas
    - _Bug_Condition: isBugCondition(input) where image is centered on canvas and offset is not accounted for_
    - _Expected_Behavior: ROISelector SHALL receive image offset parameters to adjust coordinates_
    - _Preservation: Existing behavior SHALL be preserved when offset is 0 (default)_
    - _Requirements: New requirement - ROI coordinate offset adjustment_

  - [x] 7.2 Calculate and store image offset in _display_image method
    - In `TemplateManagementDialog._display_image()` method, after calculating `new_width` and `new_height`
    - Calculate image offset (top-left corner position on canvas):
      ```python
      # Calculate image offset (top-left corner position)
      self.image_offset_x = (canvas_width - new_width) // 2
      self.image_offset_y = (canvas_height - new_height) // 2
      ```
    - Store as instance variables for use when creating ROISelector
    - This captures where the image's top-left corner is positioned on the canvas
    - _Bug_Condition: isBugCondition(input) where image is centered using anchor=tk.CENTER_
    - _Expected_Behavior: System SHALL calculate and store image offset for coordinate adjustment_
    - _Preservation: Image display behavior SHALL remain unchanged_
    - _Requirements: New requirement - Calculate image offset_

  - [x] 7.3 Adjust mouse coordinates by offset in _on_mouse_up
    - In `ROISelector._on_mouse_up()` method, after calculating x1, y1, x2, y2 from mouse events
    - Before calculating width and height, adjust coordinates by subtracting offset:
      ```python
      # Adjust for image offset on canvas
      x1 = min(self.start_x, event.x) - self.image_offset_x
      y1 = min(self.start_y, event.y) - self.image_offset_y
      x2 = max(self.start_x, event.x) - self.image_offset_x
      y2 = max(self.start_y, event.y) - self.image_offset_y
      ```
    - Then calculate width and height as before: `width = x2 - x1`, `height = y2 - y1`
    - This converts canvas coordinates to image coordinates
    - _Bug_Condition: isBugCondition(input) where mouse coordinates are canvas-absolute_
    - _Expected_Behavior: System SHALL adjust mouse coordinates by image offset before calculating ROI_
    - _Preservation: ROI calculation SHALL work correctly for both centered and full-canvas images_
    - _Requirements: New requirement - Adjust coordinates by offset_

  - [x] 7.4 Pass offset parameters when creating ROISelector instances
    - In `_on_select_recto_roi()`, `_on_select_verso_roi()`, `_on_select_washing_roi()` methods
    - When creating ROISelector instance, pass the offset parameters:
      ```python
      self.roi_selector = ROISelector(
          self.image_canvas,
          self.source_image,
          callback=self._on_recto_roi_selected,
          image_offset_x=self.image_offset_x,
          image_offset_y=self.image_offset_y
      )
      ```
    - Ensure `self.image_offset_x` and `self.image_offset_y` are initialized (default to 0 if not set)
    - This provides ROISelector with the information needed to adjust coordinates
    - _Bug_Condition: isBugCondition(input) where ROISelector doesn't know image offset_
    - _Expected_Behavior: System SHALL pass image offset to ROISelector for coordinate adjustment_
    - _Preservation: Existing ROI selection workflow SHALL remain unchanged_
    - _Requirements: New requirement - Pass offset to ROISelector_

  - [ ] 7.5 Test with datatemp.jpg to verify extracted text is complete
    - Load `data/images/datatemp.jpg` in Template Management Dialog
    - Select Recto ROI by drawing a region on the canvas
    - Select Verso ROI by drawing a region on the canvas
    - Click "Process" to crop and extract text
    - Verify that the Preview shows complete extracted text (not truncated or missing)
    - Verify that the Image Size in Preview matches the drawn ROI dimensions
    - Compare drawn ROI width (e.g., 202px) with Preview Image Size width - they should match
    - If text is complete and dimensions match, the coordinate offset fix is working correctly
    - _Bug_Condition: isBugCondition(input) where coordinates are not adjusted for offset_
    - _Expected_Behavior: System SHALL extract complete text from correctly positioned ROI_
    - _Preservation: Text extraction quality SHALL remain unchanged_
    - _Requirements: New requirement - Verify complete text extraction_

  - [x] 7.6 Verify bug condition exploration test now passes
    - **Property 3: Expected Behavior** - ROI Coordinate Offset Correction
    - **IMPORTANT**: Re-run the SAME test from task 5 - do NOT write a new test
    - The test from task 5 encodes the expected behavior
    - When this test passes, it confirms the coordinate offset bug is fixed
    - Run bug condition exploration test from step 5
    - **EXPECTED OUTCOME**: Test PASSES (confirms coordinate offset bug is fixed)
    - Verify all test cases now pass:
      - Test case 1: Draw ROI of 202px width → Cropped image is 202px (not 27px)
      - Test case 2: Draw ROI at canvas coordinates → Cropped region matches actual image region
      - Test case 3: Centered image ROI → Crop coordinates account for offset
    - _Requirements: Expected Behavior - ROI coordinates adjusted for image offset_

  - [x] 7.7 Verify preservation tests still pass
    - **Property 4: Preservation** - ROI Coordinate Calculation Behavior
    - **IMPORTANT**: Re-run the SAME tests from task 6 - do NOT write new tests
    - Run preservation property tests from step 6
    - **EXPECTED OUTCOME**: Tests PASS (confirms no regressions)
    - Verify all preservation properties still hold:
      - ROI selection with full-canvas images (no offset) works exactly as before
      - display_scale adjustment continues to work correctly
      - Callback receives correct ROI data structure
      - All existing ROI calculation behavior is preserved
    - Confirm all tests still pass after fix (no regressions)
    - _Requirements: Preservation - Existing ROI calculation behavior unchanged_

- [ ] 8. Checkpoint - Ensure all tests pass including coordinate offset fix
  - Run all unit tests for ROISelector class (including new offset tests)
  - Run all property-based tests for ROI coordinate calculation
  - Run integration tests with centered images:
    - Upload datatemp.jpg → Select Recto ROI → Select Verso ROI → Process → Verify complete text extraction
    - Upload various images → Select ROIs → Verify cropped dimensions match drawn dimensions
    - Test with different canvas sizes and image scales
  - Verify no regressions in existing functionality
  - Verify coordinate offset fix works correctly for all scenarios
  - Ensure all tests pass, ask the user if questions arise

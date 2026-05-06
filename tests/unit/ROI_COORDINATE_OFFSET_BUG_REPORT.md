# ROI Coordinate Offset Bug - Counterexamples Report

## Bug Summary

When an image is centered on canvas using `anchor=tk.CENTER`, the ROI coordinates from mouse events are canvas-absolute (`event.x`, `event.y`), but they are NOT adjusted by subtracting the image offset (top-left corner position) before calculating the ROI. This causes the cropped image to be from the wrong region or have incorrect dimensions.

## Root Cause Confirmed

The `ROISelector._on_mouse_up()` method in `src/presentation_layer/template_dialog.py` calculates ROI coordinates directly from canvas mouse events without accounting for the image offset:

```python
def _on_mouse_up(self, event):
    # ...
    # Calculate ROI
    x1 = min(self.start_x, event.x)  # ❌ Canvas coordinates used directly
    y1 = min(self.start_y, event.y)  # ❌ Canvas coordinates used directly
    x2 = max(self.start_x, event.x)
    y2 = max(self.start_y, event.y)
    # ...
```

The image is displayed centered on canvas in `_display_image()`:

```python
def _display_image(self, image: np.ndarray):
    # ...
    self.image_canvas.create_image(
        canvas_width // 2,
        canvas_height // 2,
        image=self.photo_image,
        anchor=tk.CENTER  # ✅ Image is centered, not at (0, 0)
    )
```

This means the image's top-left corner is at:
- `image_offset_x = (canvas_width - image_width) // 2`
- `image_offset_y = (canvas_height - image_height) // 2`

But these offsets are NOT subtracted from the mouse event coordinates.

## Counterexamples Found

### Test Case 1: Crop Coordinates Out of Bounds

**Setup:**
- Canvas size: 800x600
- Image size: 400x300 (centered on canvas)
- Image offset: (200, 150) - top-left corner position
- User draws ROI from (250, 200) to (452, 350) on canvas
- Canvas ROI dimensions: 202x150px

**Expected Behavior (after fix):**
- Canvas coordinates: (250, 200) to (452, 350)
- Adjust for offset: (250-200, 200-150) to (452-200, 350-150)
- Image coordinates: (50, 50) to (252, 200)
- ROI: x=50, y=50, width=202, height=150
- Cropped image: 202x150px from correct region

**Actual Behavior (unfixed code):**
- Canvas coordinates used directly: (250, 200) to (452, 350)
- ROI: x=250, y=200, width=202, height=150
- **BUG**: Crop coordinates OUT OF BOUNDS! Image is only 400x300, but x2=452 exceeds image width
- Error: `Crop region: (250, 200) to (452, 350)` is invalid for image size `400x300`

**Counterexample:**
```
Image size: 400x300
Drawn ROI on canvas: (250, 200) to (452, 350) = 202x150px
Unfixed code tries to crop: (250, 200) to (452, 350)
Result: OUT OF BOUNDS ERROR (x2=452 > image_width=400)
```

### Test Case 3: Wrong Region Cropped

**Setup:**
- Canvas size: 800x600
- Image size: 500x400 (centered on canvas)
- Image offset: (150, 100) - top-left corner position
- User draws ROI from (200, 150) to (402, 300) on canvas
- Canvas ROI dimensions: 202x150px

**Expected Behavior (after fix):**
- Canvas coordinates: (200, 150) to (402, 300)
- Adjust for offset: (200-150, 150-100) to (402-150, 300-100)
- Image coordinates: (50, 50) to (252, 200)
- ROI: x=50, y=50, width=202, height=150
- Cropped image: 202x150px from region (50, 50) to (252, 200)

**Actual Behavior (unfixed code):**
- Canvas coordinates used directly: (200, 150) to (402, 300)
- ROI: x=200, y=150, width=202, height=150
- Crop region: (200, 150) to (402, 300) on image
- **BUG**: This is within image bounds (500x400), but it's the WRONG region!
- User wanted region (50, 50) to (252, 200), but got region (200, 150) to (402, 300)

**Counterexample:**
```
Image size: 500x400
Image offset: (150, 100)
Drawn ROI on canvas: (200, 150) to (402, 300) = 202x150px
Expected image region: (50, 50) to (252, 200)
Unfixed code crops: (200, 150) to (402, 300)
Result: WRONG REGION (offset by 150, 100 pixels)
```

## Impact Analysis

### Severity: HIGH

1. **User draws 202px width ROI → Gets 27px cropped image**
   - This is the reported bug from the task description
   - Happens when canvas coordinates exceed image bounds
   - Results in either out-of-bounds error or severely truncated crop

2. **Cropped region doesn't match drawn region**
   - User visually selects a region on the canvas
   - But the cropped image is from a completely different region
   - Offset by `(image_offset_x, image_offset_y)` pixels

3. **OCR text extraction incomplete**
   - When wrong region is cropped, OCR extracts text from wrong area
   - Results in missing or incorrect text in template
   - Breaks the entire template creation workflow

## Fix Requirements

The fix must:

1. **Calculate image offset in `_display_image()`:**
   ```python
   self.image_offset_x = (canvas_width - new_width) // 2
   self.image_offset_y = (canvas_height - new_height) // 2
   ```

2. **Pass offset to `ROISelector.__init__()`:**
   ```python
   roi_selector = ROISelector(
       canvas, image, callback,
       image_offset_x=self.image_offset_x,
       image_offset_y=self.image_offset_y
   )
   ```

3. **Adjust coordinates in `_on_mouse_up()`:**
   ```python
   x1 = min(self.start_x, event.x) - self.image_offset_x
   y1 = min(self.start_y, event.y) - self.image_offset_y
   x2 = max(self.start_x, event.x) - self.image_offset_x
   y2 = max(self.start_y, event.y) - self.image_offset_y
   ```

## Test Results

- ✅ Test Case 1: **FAILED** (as expected) - Confirms out-of-bounds bug
- ✅ Test Case 2: **PASSED** (false negative) - Coordinates within bounds but wrong region
- ✅ Test Case 3: **FAILED** (as expected) - Confirms wrong region bug

## Conclusion

The bug is **CONFIRMED**. The tests successfully demonstrate that:

1. Canvas coordinates are used directly without offset adjustment
2. This causes out-of-bounds errors when coordinates exceed image dimensions
3. Even when within bounds, the wrong region is cropped
4. The image offset from centering is NOT accounted for

The tests encode the expected behavior and will validate the fix when they pass after implementation.

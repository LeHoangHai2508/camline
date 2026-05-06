"""
Bug Condition Exploration Test for ROI Coordinate Offset

**Validates: Task 5 - ROI Coordinate Offset Bug**

This test MUST FAIL on unfixed code - failure confirms the coordinate offset bug exists.
DO NOT attempt to fix the test or the code when it fails.

The bug: When an image is centered on canvas using anchor=tk.CENTER, the ROI coordinates
from mouse events are canvas-absolute (event.x, event.y), but they need to be adjusted
by subtracting the image offset (top-left corner position) before calculating the ROI.

Example: User draws 202px width ROI, but cropped image is only 27px because coordinates
are not adjusted for the image offset.

This test simulates ROI selection on a centered image and expects the cropped dimensions
to match the drawn dimensions. On unfixed code, this will FAIL.
"""

import tkinter as tk
import pytest
import numpy as np
from unittest.mock import Mock, MagicMock, patch
from hypothesis import given, strategies as st, settings, assume
from hypothesis import Phase

from src.presentation_layer.template_dialog import ROISelector
from src.application_layer.template_manager import ROI


class TestROICoordinateOffset:
    """
    Bug Condition Exploration Tests for ROI Coordinate Offset
    
    These tests are designed to FAIL on unfixed code, confirming the coordinate offset bug exists.
    They encode the expected behavior that should be satisfied after the fix.
    """
    
    def setup_method(self):
        """Set up test fixtures"""
        # Create a root window for testing
        self.root = tk.Tk()
        self.root.withdraw()  # Hide the window
        
    def teardown_method(self):
        """Clean up after tests"""
        try:
            self.root.destroy()
        except:
            pass
    
    def test_case_1_drawn_roi_width_matches_cropped_width(self):
        """
        Test Case 1: Draw ROI of 202px width → Verify cropped image matches drawn size (not 27px)
        
        **Bug Description**: User draws 202px width ROI on canvas, but cropped image is only 27px
        because coordinates are not adjusted for image offset.
        
        Expected behavior after fix: Drawn ROI dimensions should match cropped image dimensions.
        
        This test simulates:
        1. Canvas size: 800x600
        2. Image size: 400x300 (centered on canvas)
        3. Image offset: (200, 150) - top-left corner position
        4. User draws ROI from (250, 200) to (452, 350) on canvas
        5. Canvas coordinates: width=202px, height=150px
        6. Expected image coordinates after offset adjustment: (50, 50) to (252, 200)
        7. Expected cropped dimensions: 202x150px
        
        On unfixed code: Cropped dimensions will be incorrect (e.g., 27px width)
        On fixed code: Cropped dimensions will match drawn dimensions (202x150px)
        """
        # Create a canvas (800x600)
        canvas = tk.Canvas(self.root, width=800, height=600)
        canvas.pack()
        self.root.update()  # Force geometry update
        
        # Create a test image (400x300)
        test_image = np.zeros((300, 400, 3), dtype=np.uint8)
        
        # Create callback to capture ROI
        captured_roi = []
        def callback(roi):
            captured_roi.append(roi)
        
        # Create ROISelector
        # NOTE: On unfixed code, ROISelector doesn't accept image_offset parameters
        # On fixed code, it should accept image_offset_x and image_offset_y
        try:
            # Try to create with offset parameters (fixed code)
            roi_selector = ROISelector(
                canvas, 
                test_image, 
                callback=callback,
                image_offset_x=200,  # Image centered: (800-400)/2 = 200
                image_offset_y=150   # Image centered: (600-300)/2 = 150
            )
            has_offset_support = True
        except TypeError:
            # Unfixed code doesn't support offset parameters
            roi_selector = ROISelector(canvas, test_image, callback=callback)
            has_offset_support = False
        
        # Simulate mouse down event at canvas coordinates (250, 200)
        down_event = Mock()
        down_event.x = 250
        down_event.y = 200
        roi_selector._on_mouse_down(down_event)
        
        # Simulate mouse up event at canvas coordinates (452, 350)
        # This creates a 202x150 pixel ROI on the canvas
        up_event = Mock()
        up_event.x = 452
        up_event.y = 350
        roi_selector._on_mouse_up(up_event)
        
        # Verify ROI was captured
        assert len(captured_roi) == 1
        roi = captured_roi[0]
        
        # Expected behavior after fix:
        # Canvas coordinates: (250, 200) to (452, 350) = 202x150px
        # Image offset: (200, 150)
        # Image coordinates: (250-200, 200-150) to (452-200, 350-150) = (50, 50) to (252, 200)
        # ROI dimensions: 202x150px
        
        if has_offset_support:
            # Fixed code: ROI should be adjusted for offset
            # Image coordinates: (50, 50) with dimensions 202x150
            assert roi.x == 50, f"Expected x=50 (adjusted for offset), got x={roi.x}"
            assert roi.y == 50, f"Expected y=50 (adjusted for offset), got y={roi.y}"
            assert roi.width == 202, f"Expected width=202px (drawn size), got width={roi.width}"
            assert roi.height == 150, f"Expected height=150px (drawn size), got height={roi.height}"
        else:
            # Unfixed code: ROI uses canvas coordinates directly (BUG)
            # This will fail because coordinates are not adjusted
            # Canvas coordinates: (250, 200) with dimensions 202x150
            # But these are wrong for the actual image!
            assert roi.x == 250, f"Unfixed code: x should be canvas coordinate 250, got {roi.x}"
            assert roi.y == 200, f"Unfixed code: y should be canvas coordinate 200, got {roi.y}"
            assert roi.width == 202, f"Unfixed code: width should be 202, got {roi.width}"
            assert roi.height == 150, f"Unfixed code: height should be 150, got {roi.height}"
            
            # Now demonstrate the bug: if we crop the image using these coordinates,
            # we'll get the wrong region
            # Image is only 400x300, so coordinates (250, 200) are valid but wrong
            # The actual region we want is (50, 50) to (252, 200) on the image
            
            # Simulate cropping with unfixed coordinates
            crop_x1 = roi.x
            crop_y1 = roi.y
            crop_x2 = roi.x + roi.width
            crop_y2 = roi.y + roi.height
            
            # Check if crop coordinates are out of bounds (they might be!)
            if crop_x2 > test_image.shape[1] or crop_y2 > test_image.shape[0]:
                pytest.fail(
                    f"BUG CONFIRMED: Crop coordinates out of bounds! "
                    f"Image size: {test_image.shape[1]}x{test_image.shape[0]}, "
                    f"Crop region: ({crop_x1}, {crop_y1}) to ({crop_x2}, {crop_y2}). "
                    f"This proves coordinates are not adjusted for image offset."
                )
            else:
                # Crop is within bounds but wrong region
                cropped = test_image[crop_y1:crop_y2, crop_x1:crop_x2]
                pytest.fail(
                    f"BUG CONFIRMED: Cropped region dimensions don't match drawn ROI! "
                    f"Drawn: 202x150px, Cropped: {cropped.shape[1]}x{cropped.shape[0]}px. "
                    f"This proves coordinates are not adjusted for image offset."
                )
    
    def test_case_2_canvas_coordinates_to_image_coordinates(self):
        """
        Test Case 2: Draw ROI at canvas coordinates → Verify cropped region matches actual image region
        
        **Bug Description**: Canvas coordinates are not converted to image coordinates,
        causing the wrong region to be cropped.
        
        Expected behavior after fix: Canvas coordinates should be adjusted by subtracting
        image offset before calculating ROI.
        
        This test simulates:
        1. Canvas size: 1000x800
        2. Image size: 600x400 (centered on canvas)
        3. Image offset: (200, 200) - top-left corner position
        4. User draws ROI from (300, 300) to (500, 500) on canvas
        5. Canvas coordinates: (300, 300) to (500, 500) = 200x200px
        6. Expected image coordinates: (100, 100) to (300, 300) = 200x200px
        
        On unfixed code: Image coordinates will be wrong (canvas coordinates used directly)
        On fixed code: Image coordinates will be correct (adjusted for offset)
        """
        # Create a canvas (1000x800)
        canvas = tk.Canvas(self.root, width=1000, height=800)
        canvas.pack()
        self.root.update()
        
        # Create a test image (600x400)
        test_image = np.zeros((400, 600, 3), dtype=np.uint8)
        
        # Create callback to capture ROI
        captured_roi = []
        def callback(roi):
            captured_roi.append(roi)
        
        # Calculate image offset (centered on canvas)
        image_offset_x = (1000 - 600) // 2  # 200
        image_offset_y = (800 - 400) // 2   # 200
        
        # Create ROISelector
        try:
            # Try to create with offset parameters (fixed code)
            roi_selector = ROISelector(
                canvas, 
                test_image, 
                callback=callback,
                image_offset_x=image_offset_x,
                image_offset_y=image_offset_y
            )
            has_offset_support = True
        except TypeError:
            # Unfixed code doesn't support offset parameters
            roi_selector = ROISelector(canvas, test_image, callback=callback)
            has_offset_support = False
        
        # Simulate mouse down at canvas coordinates (300, 300)
        down_event = Mock()
        down_event.x = 300
        down_event.y = 300
        roi_selector._on_mouse_down(down_event)
        
        # Simulate mouse up at canvas coordinates (500, 500)
        up_event = Mock()
        up_event.x = 500
        up_event.y = 500
        roi_selector._on_mouse_up(up_event)
        
        # Verify ROI was captured
        assert len(captured_roi) == 1
        roi = captured_roi[0]
        
        if has_offset_support:
            # Fixed code: ROI should be in image coordinates
            # Canvas: (300, 300) to (500, 500)
            # Image: (300-200, 300-200) to (500-200, 500-200) = (100, 100) to (300, 300)
            assert roi.x == 100, f"Expected x=100 (image coords), got x={roi.x}"
            assert roi.y == 100, f"Expected y=100 (image coords), got y={roi.y}"
            assert roi.width == 200, f"Expected width=200px, got width={roi.width}"
            assert roi.height == 200, f"Expected height=200px, got height={roi.height}"
        else:
            # Unfixed code: ROI uses canvas coordinates (BUG)
            assert roi.x == 300, f"Unfixed code: x={roi.x}"
            assert roi.y == 300, f"Unfixed code: y={roi.y}"
            
            # Demonstrate the bug: these coordinates are out of bounds for the image!
            if roi.x >= test_image.shape[1] or roi.y >= test_image.shape[0]:
                pytest.fail(
                    f"BUG CONFIRMED: ROI coordinates out of bounds for image! "
                    f"Image size: {test_image.shape[1]}x{test_image.shape[0]}, "
                    f"ROI: ({roi.x}, {roi.y}, {roi.width}, {roi.height}). "
                    f"Canvas coordinates not adjusted for image offset."
                )
    
    def test_case_3_centered_image_roi_accounts_for_offset(self):
        """
        Test Case 3: With centered image, draw ROI → Verify crop coordinates account for offset
        
        **Bug Description**: When image is centered using anchor=tk.CENTER, the image's
        top-left corner is not at (0, 0) on the canvas. ROI coordinates must be adjusted.
        
        Expected behavior after fix: ROI coordinates should account for image offset.
        
        This test uses a concrete example from the bug report:
        - User draws 202px width ROI
        - Without offset adjustment: cropped image is 27px (WRONG)
        - With offset adjustment: cropped image is 202px (CORRECT)
        """
        # Create a canvas (800x600)
        canvas = tk.Canvas(self.root, width=800, height=600)
        canvas.pack()
        self.root.update()
        
        # Create a test image (500x400) - not filling the canvas
        test_image = np.zeros((400, 500, 3), dtype=np.uint8)
        
        # Calculate image offset (centered on canvas)
        canvas_width = 800
        canvas_height = 600
        image_width = 500
        image_height = 400
        image_offset_x = (canvas_width - image_width) // 2  # 150
        image_offset_y = (canvas_height - image_height) // 2  # 100
        
        # Create callback to capture ROI
        captured_roi = []
        def callback(roi):
            captured_roi.append(roi)
        
        # Create ROISelector
        try:
            # Try to create with offset parameters (fixed code)
            roi_selector = ROISelector(
                canvas, 
                test_image, 
                callback=callback,
                image_offset_x=image_offset_x,
                image_offset_y=image_offset_y
            )
            has_offset_support = True
        except TypeError:
            # Unfixed code doesn't support offset parameters
            roi_selector = ROISelector(canvas, test_image, callback=callback)
            has_offset_support = False
        
        # User draws ROI from canvas (200, 150) to (402, 300)
        # This is a 202x150 pixel ROI on the canvas
        down_event = Mock()
        down_event.x = 200
        down_event.y = 150
        roi_selector._on_mouse_down(down_event)
        
        up_event = Mock()
        up_event.x = 402
        up_event.y = 300
        roi_selector._on_mouse_up(up_event)
        
        # Verify ROI was captured
        assert len(captured_roi) == 1
        roi = captured_roi[0]
        
        if has_offset_support:
            # Fixed code: ROI should be adjusted for offset
            # Canvas: (200, 150) to (402, 300) = 202x150px
            # Image offset: (150, 100)
            # Image: (200-150, 150-100) to (402-150, 300-100) = (50, 50) to (252, 200)
            # ROI: x=50, y=50, width=202, height=150
            assert roi.x == 50, f"Expected x=50, got x={roi.x}"
            assert roi.y == 50, f"Expected y=50, got y={roi.y}"
            assert roi.width == 202, f"Expected width=202px (drawn size), got width={roi.width}"
            assert roi.height == 150, f"Expected height=150px (drawn size), got height={roi.height}"
            
            # Verify we can crop the image with these coordinates
            crop_x1 = roi.x
            crop_y1 = roi.y
            crop_x2 = roi.x + roi.width
            crop_y2 = roi.y + roi.height
            
            assert crop_x2 <= test_image.shape[1], "Crop x2 within image bounds"
            assert crop_y2 <= test_image.shape[0], "Crop y2 within image bounds"
            
            cropped = test_image[crop_y1:crop_y2, crop_x1:crop_x2]
            assert cropped.shape[1] == 202, f"Cropped width should be 202px, got {cropped.shape[1]}px"
            assert cropped.shape[0] == 150, f"Cropped height should be 150px, got {cropped.shape[0]}px"
        else:
            # Unfixed code: ROI uses canvas coordinates directly (BUG)
            # Canvas: (200, 150) to (402, 300) = 202x150px
            # But these are canvas coordinates, not image coordinates!
            assert roi.x == 200
            assert roi.y == 150
            assert roi.width == 202
            assert roi.height == 150
            
            # Try to crop with these coordinates
            crop_x1 = roi.x
            crop_y1 = roi.y
            crop_x2 = roi.x + roi.width
            crop_y2 = roi.y + roi.height
            
            # Image is only 500x400, so (200, 150) to (402, 300) is within bounds
            # BUT it's the wrong region! We're cropping from the wrong part of the image
            if crop_x2 <= test_image.shape[1] and crop_y2 <= test_image.shape[0]:
                cropped = test_image[crop_y1:crop_y2, crop_x1:crop_x2]
                # The cropped region is 202x150, but it's the WRONG region
                # We wanted (50, 50) to (252, 200), but we got (200, 150) to (402, 300)
                pytest.fail(
                    f"BUG CONFIRMED: Cropped wrong region! "
                    f"Canvas coords (200, 150) to (402, 300) used directly as image coords. "
                    f"Should be adjusted to (50, 50) to (252, 200) for centered image. "
                    f"Image offset ({image_offset_x}, {image_offset_y}) not accounted for."
                )
    
    @given(
        canvas_width=st.integers(min_value=600, max_value=1200),
        canvas_height=st.integers(min_value=400, max_value=900),
        image_width=st.integers(min_value=300, max_value=500),
        image_height=st.integers(min_value=200, max_value=400),
        roi_canvas_x=st.integers(min_value=50, max_value=200),
        roi_canvas_y=st.integers(min_value=50, max_value=150),
        roi_width=st.integers(min_value=50, max_value=150),
        roi_height=st.integers(min_value=50, max_value=100)
    )
    @settings(max_examples=30, phases=[Phase.generate, Phase.target])
    def test_property_centered_image_roi_coordinates_adjusted(
        self, canvas_width, canvas_height, image_width, image_height,
        roi_canvas_x, roi_canvas_y, roi_width, roi_height
    ):
        """
        Property: For all centered images, ROI coordinates should be adjusted by image offset
        
        This property-based test verifies that ROI coordinates are correctly adjusted
        for the image offset when the image is centered on the canvas.
        
        On unfixed code: This will FAIL because coordinates are not adjusted
        On fixed code: This will PASS because coordinates are adjusted
        """
        # Ensure image is smaller than canvas (so it will be centered)
        assume(image_width < canvas_width)
        assume(image_height < canvas_height)
        
        # Calculate image offset (centered)
        image_offset_x = (canvas_width - image_width) // 2
        image_offset_y = (canvas_height - image_height) // 2
        
        # Ensure ROI is within the image area on canvas
        assume(roi_canvas_x >= image_offset_x)
        assume(roi_canvas_y >= image_offset_y)
        assume(roi_canvas_x + roi_width <= image_offset_x + image_width)
        assume(roi_canvas_y + roi_height <= image_offset_y + image_height)
        
        # Create a canvas
        canvas = tk.Canvas(self.root, width=canvas_width, height=canvas_height)
        canvas.pack()
        self.root.update()
        
        # Create a test image
        test_image = np.zeros((image_height, image_width, 3), dtype=np.uint8)
        
        # Create callback to capture ROI
        captured_roi = []
        def callback(roi):
            captured_roi.append(roi)
        
        # Create ROISelector
        try:
            # Try to create with offset parameters (fixed code)
            roi_selector = ROISelector(
                canvas, 
                test_image, 
                callback=callback,
                image_offset_x=image_offset_x,
                image_offset_y=image_offset_y
            )
            has_offset_support = True
        except TypeError:
            # Unfixed code doesn't support offset parameters
            roi_selector = ROISelector(canvas, test_image, callback=callback)
            has_offset_support = False
        
        # Simulate mouse down and up events
        down_event = Mock()
        down_event.x = roi_canvas_x
        down_event.y = roi_canvas_y
        roi_selector._on_mouse_down(down_event)
        
        up_event = Mock()
        up_event.x = roi_canvas_x + roi_width
        up_event.y = roi_canvas_y + roi_height
        roi_selector._on_mouse_up(up_event)
        
        # Verify ROI was captured
        assert len(captured_roi) == 1
        roi = captured_roi[0]
        
        # Calculate expected image coordinates
        expected_image_x = roi_canvas_x - image_offset_x
        expected_image_y = roi_canvas_y - image_offset_y
        
        if has_offset_support:
            # Fixed code: ROI should be in image coordinates
            assert roi.x == expected_image_x, \
                f"Expected x={expected_image_x} (adjusted), got x={roi.x}"
            assert roi.y == expected_image_y, \
                f"Expected y={expected_image_y} (adjusted), got y={roi.y}"
            assert roi.width == roi_width, \
                f"Expected width={roi_width}, got width={roi.width}"
            assert roi.height == roi_height, \
                f"Expected height={roi_height}, got height={roi.height}"
            
            # Verify we can crop the image with these coordinates
            crop_x2 = roi.x + roi.width
            crop_y2 = roi.y + roi.height
            assert crop_x2 <= image_width, "Crop within image width"
            assert crop_y2 <= image_height, "Crop within image height"
        else:
            # Unfixed code: ROI uses canvas coordinates (BUG)
            # This test will fail on unfixed code
            assert roi.x == roi_canvas_x, f"Unfixed: x={roi.x}"
            assert roi.y == roi_canvas_y, f"Unfixed: y={roi.y}"
            
            # The bug is that canvas coordinates are used directly
            # This means we're cropping the wrong region of the image
            pytest.fail(
                f"BUG CONFIRMED: Canvas coordinates used directly without offset adjustment. "
                f"Canvas ROI: ({roi_canvas_x}, {roi_canvas_y}, {roi_width}, {roi_height}), "
                f"Image offset: ({image_offset_x}, {image_offset_y}), "
                f"Expected image ROI: ({expected_image_x}, {expected_image_y}, {roi_width}, {roi_height}), "
                f"Got: ({roi.x}, {roi.y}, {roi.width}, {roi.height})"
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

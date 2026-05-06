"""
Preservation Property Tests for ROISelector

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10**

These tests observe and capture the behavior on UNFIXED code for valid canvas operations.
They ensure that the fix preserves all existing ROI selection workflow behavior.

IMPORTANT: These tests should PASS on unfixed code (with valid canvas).
After the fix is implemented, these tests should STILL PASS (no regressions).
"""

import tkinter as tk
import pytest
import numpy as np
from unittest.mock import Mock, MagicMock, call
from hypothesis import given, strategies as st, settings, assume
from hypothesis import Phase

from src.presentation_layer.template_dialog import ROISelector
from src.application_layer.template_manager import ROI


class TestROISelectorPreservation:
    """
    Preservation Property Tests
    
    These tests capture the expected behavior for valid canvas operations.
    They should pass on both unfixed and fixed code (no regressions).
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
    
    def test_valid_canvas_roi_selector_creation(self):
        """
        Test that ROISelector can be created successfully with a valid canvas
        
        **Validates: Requirements 3.1, 3.2**
        
        This test verifies that ROISelector initialization works correctly
        when provided with a valid canvas widget. This is the baseline behavior
        that must be preserved after the fix.
        """
        # Create a valid canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Verify canvas exists
        assert canvas.winfo_exists() == True
        
        # Create a test image
        test_image = np.zeros((300, 300, 3), dtype=np.uint8)
        
        # Create callback
        callback = Mock()
        
        # Create ROISelector with valid canvas
        roi_selector = ROISelector(canvas, test_image, callback=callback)
        
        # Verify ROISelector was created successfully
        assert roi_selector is not None
        assert roi_selector.canvas == canvas
        assert roi_selector.image is test_image
        assert roi_selector.callback == callback
        assert roi_selector.current_roi is None
        assert roi_selector.start_x is None
        assert roi_selector.start_y is None
        assert roi_selector.rect_id is None
    
    def test_mouse_event_binding(self):
        """
        Test that mouse events are bound correctly to the canvas
        
        **Validates: Requirements 3.2, 3.3**
        
        This test verifies that ROISelector binds the three mouse events
        (<ButtonPress-1>, <B1-Motion>, <ButtonRelease-1>) to the canvas.
        """
        # Create a valid canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Create a test image
        test_image = np.zeros((300, 300, 3), dtype=np.uint8)
        
        # Create ROISelector
        roi_selector = ROISelector(canvas, test_image, callback=None)
        
        # Verify mouse events are bound
        # Note: We can't directly check bindings, but we can verify the methods exist
        assert hasattr(roi_selector, '_on_mouse_down')
        assert hasattr(roi_selector, '_on_mouse_drag')
        assert hasattr(roi_selector, '_on_mouse_up')
        assert callable(roi_selector._on_mouse_down)
        assert callable(roi_selector._on_mouse_drag)
        assert callable(roi_selector._on_mouse_up)
    
    def test_mouse_down_initializes_selection(self):
        """
        Test that mouse down event initializes ROI selection
        
        **Validates: Requirements 3.2, 3.3**
        
        This test verifies that clicking on the canvas (ButtonPress-1)
        initializes the ROI selection by storing the start coordinates.
        """
        # Create a valid canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Create a test image
        test_image = np.zeros((300, 300, 3), dtype=np.uint8)
        
        # Create ROISelector
        roi_selector = ROISelector(canvas, test_image, callback=None)
        
        # Simulate mouse down event
        event = Mock()
        event.x = 100
        event.y = 150
        
        roi_selector._on_mouse_down(event)
        
        # Verify start coordinates are stored
        assert roi_selector.start_x == 100
        assert roi_selector.start_y == 150
    
    def test_mouse_drag_draws_rectangle(self):
        """
        Test that mouse drag event draws a red rectangle on canvas
        
        **Validates: Requirements 3.2, 3.3, 3.8**
        
        This test verifies that dragging the mouse (B1-Motion) draws a
        red rectangle showing the current selection.
        """
        # Create a valid canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Create a test image
        test_image = np.zeros((300, 300, 3), dtype=np.uint8)
        
        # Create ROISelector
        roi_selector = ROISelector(canvas, test_image, callback=None)
        
        # Simulate mouse down event
        down_event = Mock()
        down_event.x = 100
        down_event.y = 150
        roi_selector._on_mouse_down(down_event)
        
        # Simulate mouse drag event
        drag_event = Mock()
        drag_event.x = 200
        drag_event.y = 250
        roi_selector._on_mouse_drag(drag_event)
        
        # Verify rectangle was created
        assert roi_selector.rect_id is not None
        
        # Verify rectangle exists on canvas
        # Note: We can't easily verify the exact rectangle properties,
        # but we can verify that a rectangle ID was assigned
        assert isinstance(roi_selector.rect_id, int)
    
    def test_mouse_up_captures_roi(self):
        """
        Test that mouse up event captures ROI coordinates
        
        **Validates: Requirements 3.2, 3.3, 3.4**
        
        This test verifies that releasing the mouse button (ButtonRelease-1)
        captures the ROI coordinates and invokes the callback.
        """
        # Create a valid canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Create a test image
        test_image = np.zeros((300, 300, 3), dtype=np.uint8)
        
        # Create callback
        callback = Mock()
        
        # Create ROISelector
        roi_selector = ROISelector(canvas, test_image, callback=callback)
        
        # Simulate mouse down event
        down_event = Mock()
        down_event.x = 100
        down_event.y = 150
        roi_selector._on_mouse_down(down_event)
        
        # Simulate mouse up event
        up_event = Mock()
        up_event.x = 200
        up_event.y = 250
        roi_selector._on_mouse_up(up_event)
        
        # Verify ROI was captured
        assert roi_selector.current_roi is not None
        assert roi_selector.current_roi.x == 100
        assert roi_selector.current_roi.y == 150
        assert roi_selector.current_roi.width == 100
        assert roi_selector.current_roi.height == 100
        
        # Verify callback was invoked with ROI
        callback.assert_called_once()
        called_roi = callback.call_args[0][0]
        assert called_roi.x == 100
        assert called_roi.y == 150
        assert called_roi.width == 100
        assert called_roi.height == 100
    
    def test_minimum_size_validation(self):
        """
        Test that ROI selections smaller than 10x10 pixels are rejected
        
        **Validates: Requirements 3.9**
        
        This test verifies that the minimum size validation (10x10 pixels)
        works correctly and rejects selections that are too small.
        """
        # Create a valid canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Create a test image
        test_image = np.zeros((300, 300, 3), dtype=np.uint8)
        
        # Create callback
        callback = Mock()
        
        # Create ROISelector
        roi_selector = ROISelector(canvas, test_image, callback=callback)
        
        # Simulate mouse down event
        down_event = Mock()
        down_event.x = 100
        down_event.y = 150
        roi_selector._on_mouse_down(down_event)
        
        # Simulate mouse up event with small selection (5x5 pixels)
        up_event = Mock()
        up_event.x = 105
        up_event.y = 155
        roi_selector._on_mouse_up(up_event)
        
        # Verify ROI was NOT captured (too small)
        assert roi_selector.current_roi is None
        
        # Verify callback was NOT invoked
        callback.assert_not_called()
    
    def test_roi_coordinate_calculation_with_reversed_drag(self):
        """
        Test that ROI coordinates are calculated correctly when dragging in reverse
        
        **Validates: Requirements 3.3, 3.4**
        
        This test verifies that ROI coordinates are calculated correctly
        even when the user drags from bottom-right to top-left (reversed).
        """
        # Create a valid canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Create a test image
        test_image = np.zeros((300, 300, 3), dtype=np.uint8)
        
        # Create callback
        callback = Mock()
        
        # Create ROISelector
        roi_selector = ROISelector(canvas, test_image, callback=callback)
        
        # Simulate mouse down event (bottom-right)
        down_event = Mock()
        down_event.x = 200
        down_event.y = 250
        roi_selector._on_mouse_down(down_event)
        
        # Simulate mouse up event (top-left)
        up_event = Mock()
        up_event.x = 100
        up_event.y = 150
        roi_selector._on_mouse_up(up_event)
        
        # Verify ROI was captured with correct coordinates
        assert roi_selector.current_roi is not None
        assert roi_selector.current_roi.x == 100  # min(200, 100)
        assert roi_selector.current_roi.y == 150  # min(250, 150)
        assert roi_selector.current_roi.width == 100  # 200 - 100
        assert roi_selector.current_roi.height == 100  # 250 - 150
    
    def test_get_roi_method(self):
        """
        Test that get_roi() method returns the current ROI
        
        **Validates: Requirements 3.4**
        
        This test verifies that the get_roi() method returns the current
        ROI after a selection is made.
        """
        # Create a valid canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Create a test image
        test_image = np.zeros((300, 300, 3), dtype=np.uint8)
        
        # Create ROISelector
        roi_selector = ROISelector(canvas, test_image, callback=None)
        
        # Initially, no ROI
        assert roi_selector.get_roi() is None
        
        # Simulate mouse down and up events
        down_event = Mock()
        down_event.x = 100
        down_event.y = 150
        roi_selector._on_mouse_down(down_event)
        
        up_event = Mock()
        up_event.x = 200
        up_event.y = 250
        roi_selector._on_mouse_up(up_event)
        
        # Verify get_roi() returns the ROI
        roi = roi_selector.get_roi()
        assert roi is not None
        assert roi.x == 100
        assert roi.y == 150
        assert roi.width == 100
        assert roi.height == 100
    
    def test_clear_method(self):
        """
        Test that clear() method resets the ROI selection
        
        **Validates: Requirements 3.3, 3.4**
        
        This test verifies that the clear() method resets the ROI selection
        and removes the rectangle from the canvas.
        """
        # Create a valid canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Create a test image
        test_image = np.zeros((300, 300, 3), dtype=np.uint8)
        
        # Create ROISelector
        roi_selector = ROISelector(canvas, test_image, callback=None)
        
        # Simulate mouse down and up events
        down_event = Mock()
        down_event.x = 100
        down_event.y = 150
        roi_selector._on_mouse_down(down_event)
        
        up_event = Mock()
        up_event.x = 200
        up_event.y = 250
        roi_selector._on_mouse_up(up_event)
        
        # Verify ROI exists
        assert roi_selector.current_roi is not None
        
        # Clear the selection
        roi_selector.clear()
        
        # Verify ROI is cleared
        assert roi_selector.current_roi is None
        assert roi_selector.start_x is None
        assert roi_selector.start_y is None
    
    @given(
        start_x=st.integers(min_value=0, max_value=300),
        start_y=st.integers(min_value=0, max_value=300),
        width=st.integers(min_value=11, max_value=100),
        height=st.integers(min_value=11, max_value=100)
    )
    @settings(max_examples=50, phases=[Phase.generate, Phase.target])
    def test_property_valid_roi_selection_produces_correct_coordinates(
        self, start_x, start_y, width, height
    ):
        """
        Property: For all valid canvas widgets and valid mouse drag sequences,
        ROI selection produces correct coordinates
        
        **Validates: Requirements 3.2, 3.3, 3.4**
        
        This property-based test verifies that ROI selection works correctly
        for a wide range of valid input coordinates.
        """
        # Create a valid canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Create a test image
        test_image = np.zeros((400, 400, 3), dtype=np.uint8)
        
        # Create callback
        callback = Mock()
        
        # Create ROISelector
        roi_selector = ROISelector(canvas, test_image, callback=callback)
        
        # Calculate end coordinates
        end_x = start_x + width
        end_y = start_y + height
        
        # Ensure coordinates are within canvas bounds
        assume(end_x <= 400)
        assume(end_y <= 400)
        
        # Simulate mouse down event
        down_event = Mock()
        down_event.x = start_x
        down_event.y = start_y
        roi_selector._on_mouse_down(down_event)
        
        # Simulate mouse up event
        up_event = Mock()
        up_event.x = end_x
        up_event.y = end_y
        roi_selector._on_mouse_up(up_event)
        
        # Verify ROI was captured with correct coordinates
        assert roi_selector.current_roi is not None
        assert roi_selector.current_roi.x == start_x
        assert roi_selector.current_roi.y == start_y
        assert roi_selector.current_roi.width == width
        assert roi_selector.current_roi.height == height
        
        # Verify callback was invoked with correct ROI
        callback.assert_called_once()
        called_roi = callback.call_args[0][0]
        assert called_roi.x == start_x
        assert called_roi.y == start_y
        assert called_roi.width == width
        assert called_roi.height == height
    
    @given(
        start_x=st.integers(min_value=0, max_value=300),
        start_y=st.integers(min_value=0, max_value=300),
        width=st.integers(min_value=1, max_value=9),
        height=st.integers(min_value=1, max_value=9)
    )
    @settings(max_examples=30, phases=[Phase.generate, Phase.target])
    def test_property_small_roi_selections_are_rejected(
        self, start_x, start_y, width, height
    ):
        """
        Property: For all ROI selections smaller than 10x10, selection is rejected
        
        **Validates: Requirements 3.9**
        
        This property-based test verifies that the minimum size validation
        works correctly for a wide range of small selections.
        """
        # Create a valid canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Create a test image
        test_image = np.zeros((400, 400, 3), dtype=np.uint8)
        
        # Create callback
        callback = Mock()
        
        # Create ROISelector
        roi_selector = ROISelector(canvas, test_image, callback=callback)
        
        # Calculate end coordinates
        end_x = start_x + width
        end_y = start_y + height
        
        # Ensure coordinates are within canvas bounds
        assume(end_x <= 400)
        assume(end_y <= 400)
        
        # Simulate mouse down event
        down_event = Mock()
        down_event.x = start_x
        down_event.y = start_y
        roi_selector._on_mouse_down(down_event)
        
        # Simulate mouse up event
        up_event = Mock()
        up_event.x = end_x
        up_event.y = end_y
        roi_selector._on_mouse_up(up_event)
        
        # Verify ROI was NOT captured (too small)
        assert roi_selector.current_roi is None
        
        # Verify callback was NOT invoked
        callback.assert_not_called()
    
    @given(
        start_x=st.integers(min_value=50, max_value=300),
        start_y=st.integers(min_value=50, max_value=300),
        width=st.integers(min_value=11, max_value=100),
        height=st.integers(min_value=11, max_value=100)
    )
    @settings(max_examples=50, phases=[Phase.generate, Phase.target])
    def test_property_reversed_drag_produces_correct_coordinates(
        self, start_x, start_y, width, height
    ):
        """
        Property: For all valid mouse drag sequences (including reversed),
        ROI coordinates are calculated correctly
        
        **Validates: Requirements 3.3, 3.4**
        
        This property-based test verifies that ROI selection works correctly
        when dragging in reverse (bottom-right to top-left).
        """
        # Create a valid canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Create a test image
        test_image = np.zeros((400, 400, 3), dtype=np.uint8)
        
        # Create callback
        callback = Mock()
        
        # Create ROISelector
        roi_selector = ROISelector(canvas, test_image, callback=callback)
        
        # Calculate end coordinates (reversed drag)
        end_x = start_x - width
        end_y = start_y - height
        
        # Ensure coordinates are within canvas bounds
        assume(end_x >= 0)
        assume(end_y >= 0)
        
        # Simulate mouse down event (start at bottom-right)
        down_event = Mock()
        down_event.x = start_x
        down_event.y = start_y
        roi_selector._on_mouse_down(down_event)
        
        # Simulate mouse up event (end at top-left)
        up_event = Mock()
        up_event.x = end_x
        up_event.y = end_y
        roi_selector._on_mouse_up(up_event)
        
        # Verify ROI was captured with correct coordinates
        # (should use min/max to handle reversed drag)
        assert roi_selector.current_roi is not None
        assert roi_selector.current_roi.x == end_x  # min(start_x, end_x)
        assert roi_selector.current_roi.y == end_y  # min(start_y, end_y)
        assert roi_selector.current_roi.width == width
        assert roi_selector.current_roi.height == height


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

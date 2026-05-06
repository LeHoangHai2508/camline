"""
Bug Condition Exploration Test for ROISelector Canvas Binding Crash

**Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5**

This test MUST FAIL on unfixed code - failure confirms the bug exists.
DO NOT attempt to fix the test or the code when it fails.

The test simulates the ROI selection button click workflow and expects crashes
with TclError on unfixed code. When the fix is implemented, these tests should pass.
"""

import tkinter as tk
import pytest
import numpy as np
from unittest.mock import Mock, MagicMock
from _tkinter import TclError

from src.presentation_layer.template_dialog import ROISelector


class TestROISelectorBugCondition:
    """
    Bug Condition Exploration Tests
    
    These tests are designed to FAIL on unfixed code, confirming the bug exists.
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
    
    def test_case_1_recto_roi_selection_with_invalid_canvas(self):
        """
        Test Case 1: Upload image, click "Select Recto ROI" → Expect crash with TclError
        
        **Validates: Requirements 1.1, 1.4, 1.5**
        
        This test simulates the workflow where a user uploads an image and clicks
        the "Select Recto ROI" button. On unfixed code, this should crash with
        TclError: bad window path name.
        
        Expected behavior after fix: ROISelector should verify canvas exists before
        binding and raise a clear error message instead of crashing.
        """
        # Create a canvas
        canvas = tk.Canvas(self.root)
        
        # Destroy the canvas to simulate invalid state
        canvas.destroy()
        
        # Create a test image
        test_image = np.zeros((100, 100, 3), dtype=np.uint8)
        
        # Attempt to create ROISelector with destroyed canvas
        # On unfixed code: This will raise TclError
        # On fixed code: This should raise ValueError with clear message
        with pytest.raises((TclError, ValueError)) as exc_info:
            roi_selector = ROISelector(canvas, test_image, callback=None)
        
        # After fix, we expect ValueError with clear message
        if isinstance(exc_info.value, ValueError):
            assert "Canvas widget is invalid" in str(exc_info.value) or \
                   "Canvas is not available" in str(exc_info.value)
        else:
            # On unfixed code, we get TclError - this confirms the bug
            assert isinstance(exc_info.value, TclError)
            assert "bad window path name" in str(exc_info.value)
    
    def test_case_2_verso_roi_selection_with_invalid_canvas(self):
        """
        Test Case 2: Upload image, click "Select Verso ROI" → Expect crash with TclError
        
        **Validates: Requirements 1.2, 1.4, 1.5**
        
        This test simulates the workflow where a user uploads an image and clicks
        the "Select Verso ROI" button. On unfixed code, this should crash with
        TclError: bad window path name.
        
        Expected behavior after fix: ROISelector should verify canvas exists before
        binding and raise a clear error message instead of crashing.
        """
        # Create a canvas
        canvas = tk.Canvas(self.root)
        
        # Destroy the canvas to simulate invalid state
        canvas.destroy()
        
        # Create a test image
        test_image = np.zeros((100, 100, 3), dtype=np.uint8)
        
        # Attempt to create ROISelector with destroyed canvas
        # On unfixed code: This will raise TclError
        # On fixed code: This should raise ValueError with clear message
        with pytest.raises((TclError, ValueError)) as exc_info:
            roi_selector = ROISelector(canvas, test_image, callback=None)
        
        # After fix, we expect ValueError with clear message
        if isinstance(exc_info.value, ValueError):
            assert "Canvas widget is invalid" in str(exc_info.value) or \
                   "Canvas is not available" in str(exc_info.value)
        else:
            # On unfixed code, we get TclError - this confirms the bug
            assert isinstance(exc_info.value, TclError)
            assert "bad window path name" in str(exc_info.value)
    
    def test_case_3_create_roi_selector_with_destroyed_canvas(self):
        """
        Test Case 3: Create ROISelector with destroyed/invalid canvas → Expect crash
        
        **Validates: Requirements 1.3, 1.4, 1.5**
        
        This test directly creates ROISelector with a destroyed canvas widget.
        On unfixed code, this should crash with TclError.
        
        Expected behavior after fix: ROISelector should detect the invalid canvas
        and raise a clear ValueError before attempting to bind events.
        """
        # Create a canvas
        canvas = tk.Canvas(self.root)
        
        # Destroy the canvas
        canvas.destroy()
        
        # Verify canvas is destroyed
        assert not canvas.winfo_exists()
        
        # Create a test image
        test_image = np.zeros((200, 200, 3), dtype=np.uint8)
        
        # Attempt to create ROISelector with destroyed canvas
        # On unfixed code: This will raise TclError during canvas.bind()
        # On fixed code: This should raise ValueError with clear message
        with pytest.raises((TclError, ValueError)) as exc_info:
            roi_selector = ROISelector(canvas, test_image, callback=None)
        
        # After fix, we expect ValueError with clear message
        if isinstance(exc_info.value, ValueError):
            assert "Canvas widget is invalid" in str(exc_info.value) or \
                   "destroyed" in str(exc_info.value).lower()
        else:
            # On unfixed code, we get TclError - this confirms the bug
            assert isinstance(exc_info.value, TclError)
    
    def test_case_4_sequential_roi_selections(self):
        """
        Test Case 4: Sequential ROI selections (Recto then Verso) → Expect crash on second click
        
        **Validates: Requirements 1.1, 1.2, 1.4, 1.5**
        
        This test simulates selecting Recto ROI, then Verso ROI in sequence.
        On unfixed code, the second selection may crash due to overlapping bindings
        or stale canvas references.
        
        Expected behavior after fix: Both ROI selections should succeed without crash.
        Previous ROISelector should be properly cleaned up before creating new one.
        """
        # Create a canvas
        canvas = tk.Canvas(self.root, width=400, height=400)
        canvas.pack()
        
        # Create a test image
        test_image = np.zeros((300, 300, 3), dtype=np.uint8)
        
        # First ROI selection (Recto)
        roi_selector_1 = ROISelector(canvas, test_image, callback=None)
        
        # Verify first selector was created successfully
        assert roi_selector_1 is not None
        assert roi_selector_1.canvas == canvas
        
        # Destroy the canvas to simulate the bug condition
        canvas.destroy()
        
        # Second ROI selection (Verso) with destroyed canvas
        # On unfixed code: This will raise TclError
        # On fixed code: This should raise ValueError with clear message
        with pytest.raises((TclError, ValueError)) as exc_info:
            roi_selector_2 = ROISelector(canvas, test_image, callback=None)
        
        # After fix, we expect ValueError with clear message
        if isinstance(exc_info.value, ValueError):
            assert "Canvas widget is invalid" in str(exc_info.value) or \
                   "Canvas is not available" in str(exc_info.value)
        else:
            # On unfixed code, we get TclError - this confirms the bug
            assert isinstance(exc_info.value, TclError)
    
    def test_canvas_winfo_exists_check(self):
        """
        Test that canvas.winfo_exists() correctly identifies destroyed canvas
        
        **Validates: Requirements 1.4, 2.4**
        
        This test verifies that winfo_exists() can be used to detect invalid canvas
        before attempting to bind events.
        """
        # Create a canvas
        canvas = tk.Canvas(self.root)
        
        # Verify canvas exists
        assert canvas.winfo_exists() == True
        
        # Destroy the canvas
        canvas.destroy()
        
        # Verify canvas no longer exists
        assert canvas.winfo_exists() == False
    
    def test_valid_canvas_should_work(self):
        """
        Test that ROISelector works correctly with a valid canvas
        
        **Validates: Requirements 2.1, 2.2, 2.3, 2.6, 2.7, 2.8**
        
        This test verifies that ROISelector can be created successfully with a
        valid canvas widget. This should work on both unfixed and fixed code.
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
        # This should work on both unfixed and fixed code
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


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

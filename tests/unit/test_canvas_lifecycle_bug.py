"""
Bug Condition Exploration Test for Canvas Lifecycle Error

This test reproduces Bug 1: Canvas Widget Lifecycle Error
- Tests ROISelector creation with invalid/destroyed canvas
- EXPECTED TO FAIL on unfixed code (this confirms the bug exists)
- Will PASS after fix is implemented

Property 1: Bug Condition - Canvas Validation Before Binding
FOR ALL input WHERE isBugCondition_CanvasLifecycle(input) DO
  result := ROISelector.__init__'(input.canvas, input.image, input.callback)
  ASSERT (result.raises_clear_error) AND (no_crash)
END FOR
"""

import pytest
import tkinter as tk
import numpy as np
from unittest.mock import Mock, MagicMock
from hypothesis import given, strategies as st, settings, HealthCheck
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from src.presentation_layer.template_dialog import ROISelector


class TestCanvasLifecycleBugCondition:
    """
    Bug Condition Exploration Tests for Canvas Lifecycle Error
    
    These tests are EXPECTED TO FAIL on unfixed code.
    Failure confirms the bug exists.
    """
    
    def setup_method(self):
        """Setup test fixtures"""
        self.root = tk.Tk()
        self.root.withdraw()  # Hide window
        
    def teardown_method(self):
        """Cleanup"""
        try:
            self.root.destroy()
        except:
            pass
    
    def test_invalid_canvas_raises_clear_error(self):
        """
        Test: ROISelector with invalid canvas (winfo_exists() = False) raises clear ValueError
        
        Bug Condition: Canvas where winfo_exists() returns False
        Expected Behavior (after fix): Raise ValueError with clear message
        Current Behavior (unfixed): Crashes with unclear error or TclError
        
        **Validates: Requirements 2.1, 2.2, 2.3**
        """
        # Create a canvas and immediately destroy it
        canvas = tk.Canvas(self.root)
        canvas.destroy()
        
        # Create test image
        test_image = np.zeros((100, 100, 3), dtype=np.uint8)
        callback = Mock()
        
        # Verify canvas is invalid
        assert not canvas.winfo_exists(), "Canvas should be invalid for this test"
        
        # EXPECTED BEHAVIOR (after fix): Raise ValueError with clear message
        # CURRENT BEHAVIOR (unfixed): May crash with TclError or unclear error
        with pytest.raises(ValueError) as exc_info:
            roi_selector = ROISelector(canvas, test_image, callback)
        
        # Verify error message is clear and helpful
        error_message = str(exc_info.value).lower()
        assert "canvas" in error_message, "Error message should mention canvas"
        assert ("invalid" in error_message or "destroyed" in error_message), \
            "Error message should indicate canvas is invalid or destroyed"
    
    def test_destroyed_canvas_before_binding(self):
        """
        Test: Canvas destroyed between creation and ROISelector instantiation
        
        Bug Condition: Canvas destroyed before ROISelector can bind events
        Expected Behavior (after fix): Raise ValueError with clear message
        Current Behavior (unfixed): Crashes with TclError
        
        **Validates: Requirements 2.1, 2.2, 2.3**
        """
        # Create canvas
        canvas = tk.Canvas(self.root, width=400, height=300)
        test_image = np.zeros((300, 400, 3), dtype=np.uint8)
        callback = Mock()
        
        # Destroy canvas immediately (simulates timing issue)
        canvas.destroy()
        
        # EXPECTED BEHAVIOR (after fix): Raise ValueError
        # CURRENT BEHAVIOR (unfixed): TclError or crash
        with pytest.raises(ValueError) as exc_info:
            roi_selector = ROISelector(canvas, test_image, callback)
        
        # Verify error message
        assert "canvas" in str(exc_info.value).lower()
    
    def test_canvas_not_fully_rendered(self):
        """
        Test: Canvas created but not yet rendered (timing issue)
        
        Bug Condition: Canvas widget path becomes invalid between button click and ROISelector instantiation
        Expected Behavior (after fix): Raise ValueError or handle gracefully
        Current Behavior (unfixed): May crash with ValueError
        
        **Validates: Requirements 2.1, 2.2, 2.4**
        """
        # Create canvas without calling update() to simulate not fully rendered
        canvas = tk.Canvas(self.root, width=400, height=300)
        # Don't call canvas.update() - canvas may not be fully initialized
        
        test_image = np.zeros((300, 400, 3), dtype=np.uint8)
        callback = Mock()
        
        # Check if canvas exists
        if not canvas.winfo_exists():
            # Canvas not fully initialized - should raise ValueError
            with pytest.raises(ValueError) as exc_info:
                roi_selector = ROISelector(canvas, test_image, callback)
            assert "canvas" in str(exc_info.value).lower()
        else:
            # Canvas is valid - should work (this is the preservation case)
            # This branch tests that valid canvas continues to work
            try:
                roi_selector = ROISelector(canvas, test_image, callback)
                # If we get here, canvas was valid and binding succeeded
                assert roi_selector.canvas == canvas
                # Cleanup
                roi_selector.unbind() if hasattr(roi_selector, 'unbind') else None
            except ValueError as e:
                # If ValueError is raised, it should have clear message
                assert "canvas" in str(e).lower()
    
    def test_binding_failure_handling(self):
        """
        Test: Canvas binding operations fail and are handled gracefully
        
        Bug Condition: canvas.bind() raises exception
        Expected Behavior (after fix): Catch exception and raise ValueError with meaningful message
        Current Behavior (unfixed): Unhandled exception crashes
        
        **Validates: Requirements 2.2, 2.3**
        """
        # Create a mock canvas that raises exception on bind()
        canvas = MagicMock()
        canvas.winfo_exists.return_value = True  # Canvas appears valid
        canvas.bind.side_effect = tk.TclError("invalid command name")
        
        test_image = np.zeros((100, 100, 3), dtype=np.uint8)
        callback = Mock()
        
        # EXPECTED BEHAVIOR (after fix): Catch exception and raise ValueError
        # CURRENT BEHAVIOR (unfixed): TclError propagates
        with pytest.raises((ValueError, tk.TclError)) as exc_info:
            roi_selector = ROISelector(canvas, test_image, callback)
        
        # After fix, should be ValueError with clear message
        # Before fix, may be TclError
        error_message = str(exc_info.value).lower()
        assert "canvas" in error_message or "bind" in error_message


class TestCanvasLifecyclePropertyBased:
    """
    Property-Based Tests for Canvas Lifecycle Bug Condition
    
    Uses Hypothesis to generate many test cases automatically.
    """
    
    def setup_method(self):
        """Setup test fixtures"""
        self.root = tk.Tk()
        self.root.withdraw()
    
    def teardown_method(self):
        """Cleanup"""
        try:
            self.root.destroy()
        except:
            pass
    
    @given(
        width=st.integers(min_value=10, max_value=1000),
        height=st.integers(min_value=10, max_value=1000),
        destroy_canvas=st.booleans()
    )
    @settings(
        max_examples=20,
        deadline=None,
        suppress_health_check=[HealthCheck.function_scoped_fixture]
    )
    def test_canvas_lifecycle_property(self, width, height, destroy_canvas):
        """
        Property: Canvas validation works for all canvas states
        
        Generates random canvas configurations and tests behavior.
        
        **Validates: Requirements 2.1, 2.2, 2.3, 2.4**
        """
        # Create canvas
        canvas = tk.Canvas(self.root, width=width, height=height)
        test_image = np.zeros((height, width, 3), dtype=np.uint8)
        callback = Mock()
        
        if destroy_canvas:
            # Bug condition: Destroy canvas before ROISelector creation
            canvas.destroy()
            
            # EXPECTED: Raise ValueError with clear message
            with pytest.raises(ValueError) as exc_info:
                roi_selector = ROISelector(canvas, test_image, callback)
            
            error_message = str(exc_info.value).lower()
            assert "canvas" in error_message
        else:
            # Preservation: Valid canvas should work
            canvas.update()  # Ensure canvas is fully rendered
            
            try:
                roi_selector = ROISelector(canvas, test_image, callback)
                # Valid canvas should bind successfully
                assert roi_selector.canvas == canvas
                assert roi_selector.image is not None
                # Cleanup
                if hasattr(roi_selector, 'unbind'):
                    roi_selector.unbind()
            except ValueError as e:
                # If ValueError raised, canvas must have been invalid
                assert not canvas.winfo_exists()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

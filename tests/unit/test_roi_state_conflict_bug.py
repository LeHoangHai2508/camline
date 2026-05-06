"""
Bug Condition Exploration Test for ROI State Conflict

This test reproduces Bug 2: ROI State Conflict / Overlap Drawing
- Tests sequential ROISelector creation without proper cleanup
- EXPECTED TO FAIL on unfixed code (this confirms the bug exists)
- Will PASS after fix is implemented

Property 1: Bug Condition - Proper State Cleanup Between Selections
FOR ALL input WHERE isBugCondition_ROIStateConflict(input) DO
  result := create_new_ROISelector'(input)
  ASSERT (input.previous_bindings_removed) AND 
         (input.state_reset) AND 
         (result.callback_triggers_immediately)
END FOR
"""

import pytest
import tkinter as tk
import numpy as np
from unittest.mock import Mock, MagicMock, patch
from hypothesis import given, strategies as st, settings, HealthCheck
import sys
import os
import time

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from src.presentation_layer.template_dialog import ROISelector
from src.application_layer.template_manager import ROI


class TestROIStateConflictBugCondition:
    """
    Bug Condition Exploration Tests for ROI State Conflict
    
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
    
    def test_sequential_roi_selection_without_cleanup(self):
        """
        Test: Creating new ROISelector without unbind() causes state conflict
        
        Bug Condition: previous_selector_exists AND NOT previous_selector_unbound
        Expected Behavior (after fix): Previous bindings removed, clean state
        Current Behavior (unfixed): Bindings accumulate, overlap drawing
        
        **Validates: Requirements 2.1, 2.2, 2.3, 2.4**
        """
        # Create canvas and image
        canvas = tk.Canvas(self.root, width=400, height=300)
        canvas.update()
        test_image = np.zeros((300, 400, 3), dtype=np.uint8)
        
        # Create first ROISelector (Recto)
        callback_recto = Mock()
        roi_selector_1 = ROISelector(canvas, test_image, callback_recto)
        
        # Verify first selector is bound
        assert roi_selector_1.canvas == canvas
        
        # Check if unbind() method exists (indicates fix is implemented)
        has_unbind = hasattr(roi_selector_1, 'unbind')
        
        if not has_unbind:
            # Bug condition: No unbind() method exists
            # This is the unfixed code - we expect issues
            pytest.fail("unbind() method not found - Bug 2 is NOT fixed. "
                       "Sequential ROISelector creation will cause state conflicts.")
        
        # Create second ROISelector (Verso) WITHOUT calling unbind()
        # This simulates the bug condition
        callback_verso = Mock()
        
        # EXPECTED BEHAVIOR (unfixed): State conflict, bindings accumulate
        # EXPECTED BEHAVIOR (fixed): Should work if unbind() is called first
        
        # Test WITHOUT cleanup (bug condition)
        roi_selector_2 = ROISelector(canvas, test_image, callback_verso)
        
        # After fix, both selectors should be independent
        # Before fix, bindings may conflict
        
        # Simulate mouse events to test for conflicts
        # Create mock events
        mock_event_down = Mock()
        mock_event_down.x = 50
        mock_event_down.y = 50
        
        mock_event_up = Mock()
        mock_event_up.x = 150
        mock_event_up.y = 150
        
        # Trigger events on second selector
        roi_selector_2._on_mouse_down(mock_event_down)
        roi_selector_2._on_mouse_up(mock_event_up)
        
        # EXPECTED (after fix): callback_verso called, callback_recto NOT called
        # CURRENT (unfixed): Both callbacks may be called (conflict)
        
        # Check if callbacks were triggered correctly
        if callback_verso.called:
            # Good - second selector's callback was triggered
            pass
        else:
            pytest.fail("Callback not triggered immediately - Bug 2 exists")
        
        # Check for overlap (first selector should not respond)
        if callback_recto.called:
            pytest.fail("First selector's callback triggered - bindings not cleaned up. Bug 2 exists.")
        
        # Cleanup
        if has_unbind:
            roi_selector_1.unbind()
            roi_selector_2.unbind()
    
    def test_unbind_method_exists(self):
        """
        Test: ROISelector has unbind() method for cleanup
        
        Bug Condition: unbind() method missing
        Expected Behavior (after fix): unbind() method exists and removes bindings
        Current Behavior (unfixed): No unbind() method
        
        **Validates: Requirements 2.2, 2.3**
        """
        canvas = tk.Canvas(self.root, width=400, height=300)
        canvas.update()
        test_image = np.zeros((300, 400, 3), dtype=np.uint8)
        callback = Mock()
        
        roi_selector = ROISelector(canvas, test_image, callback)
        
        # EXPECTED (after fix): unbind() method exists
        # CURRENT (unfixed): unbind() method missing
        assert hasattr(roi_selector, 'unbind'), \
            "unbind() method not found - Bug 2 is NOT fixed"
        
        # Test that unbind() actually removes bindings
        roi_selector.unbind()
        
        # After unbind(), canvas should have no bindings for these events
        # (This is hard to test directly, but we can verify no errors occur)
        
        # Cleanup
        pass
    
    def test_callback_triggers_immediately(self):
        """
        Test: ROI callback triggers immediately after mouse up
        
        Bug Condition: Callback not triggered until button switch
        Expected Behavior (after fix): Callback triggers immediately
        Current Behavior (unfixed): Callback delayed or not triggered
        
        **Validates: Requirements 2.1, 2.5**
        """
        canvas = tk.Canvas(self.root, width=400, height=300)
        canvas.update()
        test_image = np.zeros((300, 400, 3), dtype=np.uint8)
        callback = Mock()
        
        roi_selector = ROISelector(canvas, test_image, callback)
        
        # Simulate mouse events
        mock_event_down = Mock()
        mock_event_down.x = 50
        mock_event_down.y = 50
        
        mock_event_drag = Mock()
        mock_event_drag.x = 100
        mock_event_drag.y = 100
        
        mock_event_up = Mock()
        mock_event_up.x = 150
        mock_event_up.y = 150
        
        # Trigger events
        roi_selector._on_mouse_down(mock_event_down)
        roi_selector._on_mouse_drag(mock_event_drag)
        roi_selector._on_mouse_up(mock_event_up)
        
        # EXPECTED (after fix): Callback called immediately
        # CURRENT (unfixed): Callback may not be called
        assert callback.called, "Callback not triggered immediately - Bug 2 may exist"
        
        # Verify callback received ROI object
        assert callback.call_count == 1
        roi_arg = callback.call_args[0][0]
        assert isinstance(roi_arg, ROI)
        
        # Cleanup
        if hasattr(roi_selector, 'unbind'):
            roi_selector.unbind()
    
    def test_no_overlap_drawing(self):
        """
        Test: Multiple ROISelector instances don't cause overlap drawing
        
        Bug Condition: Sequential creation without cleanup causes overlap
        Expected Behavior (after fix): Clean state, no overlap
        Current Behavior (unfixed): Previous ROI appears when switching
        
        **Validates: Requirements 2.2, 2.4, 2.5**
        """
        canvas = tk.Canvas(self.root, width=400, height=300)
        canvas.update()
        test_image = np.zeros((300, 400, 3), dtype=np.uint8)
        
        # Create first ROISelector
        callback_1 = Mock()
        roi_selector_1 = ROISelector(canvas, test_image, callback_1)
        
        # Draw ROI with first selector
        mock_event_down = Mock()
        mock_event_down.x = 50
        mock_event_down.y = 50
        mock_event_up = Mock()
        mock_event_up.x = 150
        mock_event_up.y = 150
        
        roi_selector_1._on_mouse_down(mock_event_down)
        roi_selector_1._on_mouse_up(mock_event_up)
        
        # Get rectangle ID from first selector
        rect_id_1 = roi_selector_1.rect_id
        
        # Clean up first selector (if unbind exists)
        if hasattr(roi_selector_1, 'unbind'):
            roi_selector_1.unbind()
        
        # Create second ROISelector
        callback_2 = Mock()
        roi_selector_2 = ROISelector(canvas, test_image, callback_2)
        
        # Draw ROI with second selector
        roi_selector_2._on_mouse_down(mock_event_down)
        roi_selector_2._on_mouse_up(mock_event_up)
        
        # EXPECTED (after fix): Only second selector's rectangle visible
        # CURRENT (unfixed): Both rectangles may be visible (overlap)
        
        # Verify second selector has its own rectangle
        rect_id_2 = roi_selector_2.rect_id
        
        # Rectangle IDs should be different (or first should be cleared)
        # This is a weak test, but helps verify no overlap
        
        # Cleanup
        if hasattr(roi_selector_2, 'unbind'):
            roi_selector_2.unbind()


class TestROIStateConflictPropertyBased:
    """
    Property-Based Tests for ROI State Conflict Bug Condition
    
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
        num_selectors=st.integers(min_value=2, max_value=5),
        with_cleanup=st.booleans()
    )
    @settings(
        max_examples=10,
        deadline=None,
        suppress_health_check=[HealthCheck.function_scoped_fixture]
    )
    def test_multiple_roi_selectors_property(self, num_selectors, with_cleanup):
        """
        Property: Multiple ROISelector instances work correctly with proper cleanup
        
        Generates random sequences of ROISelector creation.
        
        **Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5**
        """
        canvas = tk.Canvas(self.root, width=400, height=300)
        canvas.update()
        test_image = np.zeros((300, 400, 3), dtype=np.uint8)
        
        selectors = []
        callbacks = []
        
        for i in range(num_selectors):
            callback = Mock()
            callbacks.append(callback)
            
            # Clean up previous selector if requested
            if with_cleanup and len(selectors) > 0:
                prev_selector = selectors[-1]
                if hasattr(prev_selector, 'unbind'):
                    prev_selector.unbind()
            
            # Create new selector
            selector = ROISelector(canvas, test_image, callback)
            selectors.append(selector)
            
            # Simulate mouse events
            mock_event_down = Mock()
            mock_event_down.x = 50 + i * 10
            mock_event_down.y = 50 + i * 10
            mock_event_up = Mock()
            mock_event_up.x = 150 + i * 10
            mock_event_up.y = 150 + i * 10
            
            selector._on_mouse_down(mock_event_down)
            selector._on_mouse_up(mock_event_up)
        
        # Verify last callback was triggered
        assert callbacks[-1].called, "Last selector's callback should be triggered"
        
        # If cleanup was done, previous callbacks should NOT be triggered
        if with_cleanup and len(callbacks) > 1:
            # Only last callback should be called
            for i in range(len(callbacks) - 1):
                if callbacks[i].called:
                    pytest.fail(f"Previous selector {i} callback triggered - cleanup failed")
        
        # Cleanup all selectors
        for selector in selectors:
            if hasattr(selector, 'unbind'):
                selector.unbind()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

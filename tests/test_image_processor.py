"""
Unit tests for image_processor module

Tests the Golden Config preprocessing pipeline.
"""

import sys
import os
import cv2
import numpy as np
import pytest

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.processing_layer.image_processor import (
    preprocess_for_ocr,
    preprocess_for_ocr_fast,
    preprocess_for_ocr_aggressive,
    preprocess_for_ocr_minimal,
    validate_image_quality,
    get_image_stats
)


class TestImageProcessor:
    """Test suite for image_processor module"""
    
    def test_preprocess_for_ocr_basic(self):
        """Test basic preprocessing pipeline"""
        # Create a simple test image (200x100 with text-like pattern)
        image = np.ones((100, 200), dtype=np.uint8) * 255
        cv2.putText(image, "TEST", (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, 0, 2)
        
        # Preprocess
        result = preprocess_for_ocr(image, save_debug=False)
        
        # Verify output
        assert result is not None
        assert result.shape[0] == 200  # Height doubled (100 * 2)
        assert result.shape[1] == 400  # Width doubled (200 * 2)
        assert result.dtype == np.uint8
        
    def test_preprocess_for_ocr_fast(self):
        """Test fast preprocessing (no debug output)"""
        image = np.ones((100, 200), dtype=np.uint8) * 128
        
        result = preprocess_for_ocr_fast(image)
        
        assert result is not None
        assert result.shape[0] == 200
        assert result.shape[1] == 400
        
    def test_preprocess_bgr_image(self):
        """Test preprocessing with BGR color image"""
        # Create BGR image
        image = np.ones((100, 200, 3), dtype=np.uint8) * 128
        
        result = preprocess_for_ocr(image, save_debug=False)
        
        # Should convert to grayscale and process
        assert result is not None
        assert len(result.shape) == 2  # Grayscale output
        assert result.shape[0] == 200
        assert result.shape[1] == 400
        
    def test_validate_image_quality_valid(self):
        """Test image quality validation with valid image"""
        image = np.ones((100, 200), dtype=np.uint8) * 128
        
        is_valid, error = validate_image_quality(image)
        
        assert is_valid is True
        assert error == ""
        
    def test_validate_image_quality_empty(self):
        """Test image quality validation with empty image"""
        image = None
        
        is_valid, error = validate_image_quality(image)
        
        assert is_valid is False
        assert "Empty" in error
        
    def test_validate_image_quality_too_small(self):
        """Test image quality validation with too small image"""
        image = np.ones((30, 40), dtype=np.uint8) * 128
        
        is_valid, error = validate_image_quality(image)
        
        assert is_valid is False
        assert "too small" in error
        
    def test_validate_image_quality_blank_dark(self):
        """Test image quality validation with blank dark image"""
        image = np.ones((100, 200), dtype=np.uint8) * 5  # Very dark
        
        is_valid, error = validate_image_quality(image)
        
        assert is_valid is False
        assert "blank" in error.lower()
        
    def test_validate_image_quality_blank_bright(self):
        """Test image quality validation with blank bright image"""
        image = np.ones((100, 200), dtype=np.uint8) * 250  # Very bright
        
        is_valid, error = validate_image_quality(image)
        
        assert is_valid is False
        assert "blank" in error.lower()
        
    def test_get_image_stats(self):
        """Test image statistics calculation"""
        image = np.ones((100, 200), dtype=np.uint8) * 128
        
        stats = get_image_stats(image)
        
        assert 'shape' in stats
        assert 'mean' in stats
        assert 'std' in stats
        assert 'min' in stats
        assert 'max' in stats
        assert 'dtype' in stats
        
        assert stats['shape'] == (100, 200)
        assert stats['mean'] == pytest.approx(128.0, abs=1.0)
        
    def test_get_image_stats_empty(self):
        """Test image statistics with empty image"""
        image = None
        
        stats = get_image_stats(image)
        
        assert stats['shape'] == (0, 0)
        assert stats['mean'] == 0.0
        
    def test_preprocess_aggressive(self):
        """Test aggressive preprocessing variant"""
        image = np.ones((100, 200), dtype=np.uint8) * 128
        
        result = preprocess_for_ocr_aggressive(image)
        
        # Should upscale 3x
        assert result is not None
        assert result.shape[0] == 300  # Height tripled
        assert result.shape[1] == 600  # Width tripled
        
    def test_preprocess_minimal(self):
        """Test minimal preprocessing variant"""
        image = np.ones((800, 1000), dtype=np.uint8) * 128
        
        result = preprocess_for_ocr_minimal(image)
        
        # Should NOT upscale
        assert result is not None
        assert result.shape[0] == 800  # Same height
        assert result.shape[1] == 1000  # Same width
        
    def test_upscaling_quality(self):
        """Test that upscaling produces expected size"""
        # Small ROI (typical use case)
        small_roi = np.ones((80, 200), dtype=np.uint8) * 128
        
        result = preprocess_for_ocr(small_roi, save_debug=False)
        
        # Should be exactly 2x
        assert result.shape[0] == 160
        assert result.shape[1] == 400
        
    def test_binary_output(self):
        """Test that output is binary (0 or 255)"""
        image = np.ones((100, 200), dtype=np.uint8) * 128
        
        result = preprocess_for_ocr(image, save_debug=False)
        
        # Check that all values are either 0 or 255
        unique_values = np.unique(result)
        assert len(unique_values) <= 2
        assert all(v in [0, 255] for v in unique_values)


if __name__ == '__main__':
    # Run tests
    pytest.main([__file__, '-v'])

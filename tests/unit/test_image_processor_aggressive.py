"""
Unit tests for preprocess_for_ocr_aggressive function

Tests verify:
1. Function exists and is callable
2. Upscale 3x is applied correctly
3. CLAHE clipLimit=3.0 is used
4. Debug images are saved with "aggressive" prefix
5. Logging confirms upscale operation
"""

import pytest
import numpy as np
import cv2
from pathlib import Path
import logging
from src.processing_layer.image_processor import preprocess_for_ocr_aggressive


def test_aggressive_preprocessing_exists():
    """Test that preprocess_for_ocr_aggressive function exists and is callable"""
    assert callable(preprocess_for_ocr_aggressive)


def test_aggressive_preprocessing_upscale_3x():
    """Test that aggressive preprocessing upscales image by 3x"""
    # Create a small test image (100x50)
    test_image = np.random.randint(0, 255, (50, 100), dtype=np.uint8)
    
    # Apply aggressive preprocessing
    result = preprocess_for_ocr_aggressive(test_image, save_debug=False)
    
    # Verify output is 3x larger (50x100 → 150x300)
    expected_height = 50 * 3
    expected_width = 100 * 3
    
    assert result.shape[0] == expected_height, f"Expected height {expected_height}, got {result.shape[0]}"
    assert result.shape[1] == expected_width, f"Expected width {expected_width}, got {result.shape[1]}"


def test_aggressive_preprocessing_returns_binary():
    """Test that aggressive preprocessing returns binary image"""
    # Create a test image
    test_image = np.random.randint(0, 255, (50, 100), dtype=np.uint8)
    
    # Apply aggressive preprocessing
    result = preprocess_for_ocr_aggressive(test_image, save_debug=False)
    
    # Verify output is binary (only 0 and 255 values)
    unique_values = np.unique(result)
    assert len(unique_values) <= 2, f"Expected binary image, got {len(unique_values)} unique values"
    assert all(v in [0, 255] for v in unique_values), f"Expected only 0 and 255, got {unique_values}"


def test_aggressive_preprocessing_with_color_image():
    """Test that aggressive preprocessing handles color images correctly"""
    # Create a color test image (BGR)
    test_image = np.random.randint(0, 255, (50, 100, 3), dtype=np.uint8)
    
    # Apply aggressive preprocessing
    result = preprocess_for_ocr_aggressive(test_image, save_debug=False)
    
    # Verify output is grayscale and upscaled 3x
    assert len(result.shape) == 2, "Expected grayscale output"
    assert result.shape[0] == 50 * 3, "Expected 3x height"
    assert result.shape[1] == 100 * 3, "Expected 3x width"


def test_aggressive_preprocessing_debug_images(tmp_path, monkeypatch):
    """Test that debug images are saved with 'aggressive' prefix"""
    # Temporarily change the debug directory to tmp_path
    import src.processing_layer.image_processor as img_proc
    
    # Create a test image
    test_image = np.random.randint(0, 255, (50, 100), dtype=np.uint8)
    
    # Mock the debug directory to use tmp_path
    original_save = img_proc._save_debug_image
    saved_files = []
    
    def mock_save(image, stage, prefix=""):
        # Save to tmp_path instead
        debug_dir = tmp_path / "debug_ocr"
        debug_dir.mkdir(parents=True, exist_ok=True)
        filename = f"test_{prefix}_{stage}.png"
        filepath = debug_dir / filename
        cv2.imwrite(str(filepath), image)
        saved_files.append((stage, prefix))
    
    monkeypatch.setattr(img_proc, '_save_debug_image', mock_save)
    
    # Apply aggressive preprocessing with debug enabled
    result = preprocess_for_ocr_aggressive(test_image, save_debug=True, debug_prefix="test")
    
    # Verify debug images were saved with "aggressive" suffix
    stages = [stage for stage, prefix in saved_files]
    assert '1_grayscale_aggressive' in stages
    assert '2_upscaled_3x_aggressive' in stages
    assert '3_sharpened_aggressive' in stages
    assert '4_denoised_aggressive' in stages
    assert '5_clahe_3.0_aggressive' in stages
    assert '6_binary_otsu_aggressive_final' in stages


def test_aggressive_preprocessing_logging(caplog):
    """Test that logging confirms upscale operation"""
    # Create a test image
    test_image = np.random.randint(0, 255, (50, 100), dtype=np.uint8)
    
    # Capture logs
    with caplog.at_level(logging.INFO):
        result = preprocess_for_ocr_aggressive(test_image, save_debug=False)
    
    # Verify logging messages
    log_messages = [record.message for record in caplog.records]
    
    # Check for upscale confirmation log
    upscale_logs = [msg for msg in log_messages if "Aggressive upscale" in msg and "(3x)" in msg]
    assert len(upscale_logs) > 0, "Expected upscale confirmation log"
    
    # Check for preprocessing completion log
    completion_logs = [msg for msg in log_messages if "Applied aggressive preprocessing" in msg]
    assert len(completion_logs) > 0, "Expected preprocessing completion log"


def test_aggressive_preprocessing_shape_logging(caplog):
    """Test that logging includes shape information"""
    # Create a test image with known dimensions
    test_image = np.random.randint(0, 255, (50, 100), dtype=np.uint8)
    
    # Capture logs
    with caplog.at_level(logging.INFO):
        result = preprocess_for_ocr_aggressive(test_image, save_debug=False)
    
    # Verify shape information in logs
    log_messages = [record.message for record in caplog.records]
    
    # Check for shape information: (50, 100) → (150, 300)
    shape_logs = [msg for msg in log_messages if "(50, 100)" in msg and "(150, 300)" in msg]
    assert len(shape_logs) > 0, f"Expected shape information in logs, got: {log_messages}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

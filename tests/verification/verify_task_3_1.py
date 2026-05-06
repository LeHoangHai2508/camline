"""
Verification script for Task 3.1: Verify and enhance image_processor.py

This script verifies:
1. ✓ preprocess_for_ocr_aggressive() function exists
2. ✓ Upscale 3x with LANCZOS4 interpolation
3. ✓ CLAHE clipLimit=3.0
4. ✓ Correct sharpen kernel [[-1, -2, -1], [-2, 13, -2], [-1, -2, -1]]
5. ✓ Logging for upscale confirmation
6. ✓ Debug image saving with "aggressive" prefix
7. ✓ Function exported in __init__.py
"""

import sys
import numpy as np
import cv2
import logging
from pathlib import Path

# Setup logging to see the output
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

print("=" * 70)
print("TASK 3.1 VERIFICATION: preprocess_for_ocr_aggressive()")
print("=" * 70)

# Test 1: Function exists and is importable
print("\n[TEST 1] Verify function exists and is importable")
try:
    from src.processing_layer import preprocess_for_ocr_aggressive
    print("✓ Function successfully imported from src.processing_layer")
except ImportError as e:
    print(f"✗ Import failed: {e}")
    sys.exit(1)

# Test 2: Verify function signature
print("\n[TEST 2] Verify function signature")
import inspect
sig = inspect.signature(preprocess_for_ocr_aggressive)
params = list(sig.parameters.keys())
print(f"Function parameters: {params}")
assert 'image' in params, "Missing 'image' parameter"
assert 'save_debug' in params, "Missing 'save_debug' parameter"
assert 'debug_prefix' in params, "Missing 'debug_prefix' parameter"
print("✓ Function has correct parameters: image, save_debug, debug_prefix")

# Test 3: Verify 3x upscaling
print("\n[TEST 3] Verify 3x upscaling")
test_image = np.random.randint(0, 255, (50, 100), dtype=np.uint8)
print(f"Input image shape: {test_image.shape}")

result = preprocess_for_ocr_aggressive(test_image, save_debug=False)
print(f"Output image shape: {result.shape}")

expected_height = 50 * 3
expected_width = 100 * 3
assert result.shape[0] == expected_height, f"Height mismatch: expected {expected_height}, got {result.shape[0]}"
assert result.shape[1] == expected_width, f"Width mismatch: expected {expected_width}, got {result.shape[1]}"
print(f"✓ Upscale 3x verified: (50, 100) → (150, 300)")

# Test 4: Verify CLAHE clipLimit=3.0 (check source code)
print("\n[TEST 4] Verify CLAHE clipLimit=3.0 in source code")
import src.processing_layer.image_processor as img_proc
source = inspect.getsource(img_proc.preprocess_for_ocr_aggressive)
assert "clipLimit=3.0" in source, "CLAHE clipLimit=3.0 not found in source"
print("✓ CLAHE clipLimit=3.0 confirmed in source code")

# Test 5: Verify sharpen kernel
print("\n[TEST 5] Verify sharpen kernel [[-1, -2, -1], [-2, 13, -2], [-1, -2, -1]]")
assert "[-1, -2, -1]" in source, "Sharpen kernel row 1 not found"
assert "[-2, 13, -2]" in source, "Sharpen kernel row 2 not found"
print("✓ Correct sharpen kernel confirmed in source code")

# Test 6: Verify LANCZOS4 interpolation
print("\n[TEST 6] Verify LANCZOS4 interpolation")
assert "cv2.INTER_LANCZOS4" in source, "LANCZOS4 interpolation not found"
print("✓ LANCZOS4 interpolation confirmed in source code")

# Test 7: Verify logging for upscale confirmation
print("\n[TEST 7] Verify logging for upscale confirmation")
assert "Aggressive upscale" in source, "Upscale logging not found"
assert "(3x)" in source, "3x indicator not found in logging"
print("✓ Upscale confirmation logging confirmed in source code")

# Test 8: Verify debug image saving with "aggressive" prefix
print("\n[TEST 8] Verify debug image saving with 'aggressive' prefix")
assert "_save_debug_image" in source, "Debug image saving not found"
assert "aggressive" in source, "'aggressive' prefix not found"
assert "2_upscaled_3x_aggressive" in source, "Upscale debug image not found"
assert "5_clahe_3.0_aggressive" in source, "CLAHE debug image not found"
print("✓ Debug image saving with 'aggressive' prefix confirmed")

# Test 9: Verify function is exported in __init__.py
print("\n[TEST 9] Verify function is exported in __init__.py")
init_file = Path("src/processing_layer/__init__.py")
init_content = init_file.read_text()
assert "preprocess_for_ocr_aggressive" in init_content, "Function not found in __init__.py"
assert "'preprocess_for_ocr_aggressive'" in init_content or '"preprocess_for_ocr_aggressive"' in init_content, "Function not in __all__"
print("✓ Function properly exported in __init__.py")

# Test 10: Functional test with real preprocessing
print("\n[TEST 10] Functional test with real preprocessing")
# Create a test image with text-like patterns
test_image = np.zeros((100, 200), dtype=np.uint8)
# Add some "text" patterns
cv2.rectangle(test_image, (50, 30), (70, 70), 128, -1)
cv2.rectangle(test_image, (80, 30), (100, 70), 128, -1)
cv2.rectangle(test_image, (110, 30), (130, 70), 128, -1)

print(f"Test image shape: {test_image.shape}")
result = preprocess_for_ocr_aggressive(test_image, save_debug=False)
print(f"Result shape: {result.shape}")
print(f"Result dtype: {result.dtype}")
print(f"Result unique values: {np.unique(result)}")

assert result.shape == (300, 600), f"Expected (300, 600), got {result.shape}"
assert result.dtype == np.uint8, f"Expected uint8, got {result.dtype}"
assert len(np.unique(result)) <= 2, f"Expected binary image, got {len(np.unique(result))} unique values"
print("✓ Functional test passed: preprocessing works correctly")

# Summary
print("\n" + "=" * 70)
print("TASK 3.1 VERIFICATION COMPLETE")
print("=" * 70)
print("\n✓ All verification checks passed!")
print("\nVerified enhancements:")
print("  1. ✓ Function exists with correct signature")
print("  2. ✓ Upscale 3x with LANCZOS4 interpolation")
print("  3. ✓ CLAHE clipLimit=3.0")
print("  4. ✓ Correct sharpen kernel [[-1, -2, -1], [-2, 13, -2], [-1, -2, -1]]")
print("  5. ✓ Logging for upscale confirmation")
print("  6. ✓ Debug image saving with 'aggressive' prefix")
print("  7. ✓ Function exported in __init__.py")
print("\nTask 3.1 is COMPLETE and ready for integration.")

"""
Quick test to verify preprocessing with upscale 2x
"""

import cv2
import numpy as np
from src.processing_layer.simple_ocr import TesseractOCR, SimpleOCR


def create_test_image(text: str, size=(200, 50)) -> np.ndarray:
    """Create a simple test image"""
    image = np.ones((size[1], size[0], 3), dtype=np.uint8) * 255
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(image, text, (10, 35), font, 1.0, (0, 0, 0), 2)
    return image


def test_preprocessing():
    """Test that preprocessing upscales 2x"""
    print("=" * 70)
    print("Testing Preprocessing (Upscale 2x)")
    print("=" * 70)
    
    ocr = TesseractOCR()
    
    # Create small image
    small_image = create_test_image("TEST", size=(200, 50))
    print(f"\nOriginal image size: {small_image.shape}")
    
    # Preprocess
    preprocessed = ocr._preprocess_for_ocr(small_image)
    print(f"Preprocessed image size: {preprocessed.shape}")
    
    # Check upscale
    expected_h = small_image.shape[0] * 2
    expected_w = small_image.shape[1] * 2
    
    if preprocessed.shape[0] == expected_h and preprocessed.shape[1] == expected_w:
        print(f"\n✓ SUCCESS: Image upscaled 2x correctly!")
        print(f"  {small_image.shape[:2]} → {preprocessed.shape}")
        return True
    else:
        print(f"\n✗ FAIL: Image NOT upscaled!")
        print(f"  Expected: ({expected_h}, {expected_w})")
        print(f"  Got: {preprocessed.shape}")
        return False


def test_simple_ocr():
    """Test SimpleOCR extracts text"""
    print("\n" + "=" * 70)
    print("Testing SimpleOCR Text Extraction")
    print("=" * 70)
    
    ocr = SimpleOCR()
    
    # Create test image
    test_image = create_test_image("HELLO", size=(300, 80))
    print(f"\nTest image size: {test_image.shape}")
    
    # Extract text
    text = ocr.extract_text(test_image)
    print(f"Extracted text: '{text}'")
    
    if text and len(text.strip()) > 0:
        print(f"\n✓ SUCCESS: OCR extracted text!")
        return True
    else:
        print(f"\n✗ FAIL: OCR returned empty text!")
        return False


if __name__ == "__main__":
    print("Quick OCR Test\n")
    
    result1 = test_preprocessing()
    result2 = test_simple_ocr()
    
    print("\n" + "=" * 70)
    print("Summary:")
    print(f"  Preprocessing: {'✓ PASS' if result1 else '✗ FAIL'}")
    print(f"  Text Extraction: {'✓ PASS' if result2 else '✗ FAIL'}")
    print("=" * 70)
    
    if result1 and result2:
        print("\n✓ All tests PASSED!")
        exit(0)
    else:
        print("\n✗ Some tests FAILED!")
        exit(1)

"""
Test script to verify HybridOCR and EasyOCR implementation
"""

import cv2
import numpy as np
import sys
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

from src.processing_layer.simple_ocr import (
    HybridOCR, EasyOCREngine, SimpleOCR
)


def create_test_image_with_text(text: str, size=(400, 100)) -> np.ndarray:
    """Create a simple test image with text"""
    image = np.ones((size[1], size[0], 3), dtype=np.uint8) * 255
    
    # Add text
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = 1.5
    thickness = 2
    
    # Get text size to center it
    (text_width, text_height), _ = cv2.getTextSize(text, font, font_scale, thickness)
    x = (size[0] - text_width) // 2
    y = (size[1] + text_height) // 2
    
    cv2.putText(image, text, (x, y), font, font_scale, (0, 0, 0), thickness)
    
    return image


def test_easyocr_engine():
    """Test EasyOCR engine directly"""
    print("\n" + "=" * 70)
    print("Testing EasyOCR Engine")
    print("=" * 70)
    
    try:
        # Create EasyOCR engine
        print("Initializing EasyOCR with languages: en, ru, ch_sim...")
        ocr = EasyOCREngine(lang_list=['en', 'ru', 'ch_sim'], use_gpu=False)
        print("✓ EasyOCR initialized")
        
        # Create test image
        test_image = create_test_image_with_text("HELLO WORLD")
        print("✓ Test image created")
        
        # Extract text
        print("Extracting text...")
        result = ocr.extract_text(test_image)
        
        print(f"\nResults:")
        print(f"  - Text: '{result.full_text}'")
        print(f"  - Success: {result.success}")
        print(f"  - Processing time: {result.processing_time:.3f}s")
        print(f"  - Regions found: {len(result.regions)}")
        
        if result.success and result.full_text:
            print("✓ EasyOCR working correctly!")
            return True
        else:
            print("✗ EasyOCR returned empty result")
            return False
            
    except ImportError as e:
        print(f"✗ EasyOCR not installed: {e}")
        print("  Install with: pip install easyocr")
        return False
    except Exception as e:
        print(f"✗ EasyOCR test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_hybrid_ocr():
    """Test HybridOCR with Tesseract + EasyOCR fallback"""
    print("\n" + "=" * 70)
    print("Testing HybridOCR (Tesseract + EasyOCR fallback)")
    print("=" * 70)
    
    try:
        # Create HybridOCR engine
        print("Initializing HybridOCR...")
        ocr = HybridOCR(lang='eng+rus+ell', use_easy_gpu=False)
        print("✓ HybridOCR initialized")
        
        # Test 1: Clean text (should use Tesseract)
        print("\n--- Test 1: Clean text (Tesseract should succeed) ---")
        test_image1 = create_test_image_with_text("HELLO WORLD")
        result1 = ocr.extract_text(test_image1)
        
        print(f"Results:")
        print(f"  - Text: '{result1.full_text}'")
        print(f"  - Success: {result1.success}")
        print(f"  - Processing time: {result1.processing_time:.3f}s")
        
        # Test 2: Small ROI (may trigger EasyOCR fallback)
        print("\n--- Test 2: Small ROI (may trigger EasyOCR fallback) ---")
        small_image = create_test_image_with_text("TEST", size=(200, 50))
        result2 = ocr.extract_text(small_image)
        
        print(f"Results:")
        print(f"  - Text: '{result2.full_text}'")
        print(f"  - Success: {result2.success}")
        print(f"  - Processing time: {result2.processing_time:.3f}s")
        
        if result1.success or result2.success:
            print("\n✓ HybridOCR working!")
            return True
        else:
            print("\n✗ HybridOCR failed on all tests")
            return False
            
    except Exception as e:
        print(f"✗ HybridOCR test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_simple_ocr():
    """Test SimpleOCR (backward compatibility)"""
    print("\n" + "=" * 70)
    print("Testing SimpleOCR (Backward Compatibility)")
    print("=" * 70)
    
    try:
        # Create SimpleOCR
        print("Initializing SimpleOCR...")
        ocr = SimpleOCR()
        print("✓ SimpleOCR initialized")
        
        # Create test image
        test_image = create_test_image_with_text("SIMPLE TEST")
        print("✓ Test image created")
        
        # Extract text
        print("Extracting text...")
        text = ocr.extract_text(test_image)
        
        print(f"\nResults:")
        print(f"  - Text: '{text}'")
        
        if text and len(text.strip()) > 0:
            print("✓ SimpleOCR working correctly!")
            return True
        else:
            print("✗ SimpleOCR returned empty text")
            return False
            
    except Exception as e:
        print(f"✗ SimpleOCR test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_preprocessing():
    """Test preprocessing with upscale 2x"""
    print("\n" + "=" * 70)
    print("Testing Preprocessing (Upscale 2x)")
    print("=" * 70)
    
    try:
        from src.processing_layer.simple_ocr import TesseractOCR
        
        ocr = TesseractOCR()
        
        # Create small image (should be upscaled)
        small_image = create_test_image_with_text("UPSCALE", size=(200, 50))
        print(f"Original image size: {small_image.shape}")
        
        # Preprocess
        preprocessed = ocr._preprocess_for_ocr(small_image)
        print(f"Preprocessed image size: {preprocessed.shape}")
        
        # Check if upscaled 2x
        expected_height = small_image.shape[0] * 2
        expected_width = small_image.shape[1] * 2
        
        if preprocessed.shape[0] == expected_height and preprocessed.shape[1] == expected_width:
            print(f"✓ Image upscaled 2x correctly: {small_image.shape} → {preprocessed.shape}")
            return True
        else:
            print(f"✗ Image NOT upscaled correctly!")
            print(f"  Expected: ({expected_height}, {expected_width})")
            print(f"  Got: {preprocessed.shape}")
            return False
            
    except Exception as e:
        print(f"✗ Preprocessing test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests"""
    print("=" * 70)
    print("HybridOCR + EasyOCR Test Suite")
    print("=" * 70)
    
    results = {}
    
    # Run tests
    results['preprocessing'] = test_preprocessing()
    results['easyocr'] = test_easyocr_engine()
    results['hybrid'] = test_hybrid_ocr()
    results['simple'] = test_simple_ocr()
    
    # Summary
    print("\n" + "=" * 70)
    print("Test Summary")
    print("=" * 70)
    
    for test_name, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    all_passed = all(results.values())
    
    print("\n" + "=" * 70)
    if all_passed:
        print("✓ All tests PASSED!")
    else:
        print("✗ Some tests FAILED")
    print("=" * 70)
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())

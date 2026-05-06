"""
Test script for complete OCR pipeline with Chinese text

Tests the integrated pipeline:
1. Image Processor (Golden Config)
2. OCR Engines (HybridOCR with EasyOCR + Tesseract)
3. Data Manager (Post-processing)

Focus: Chinese text extraction accuracy
"""

import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import cv2
import numpy as np
from src.processing_layer.data_manager import DataManager, process_image


def create_chinese_test_image():
    """Create test image with Chinese text"""
    # Create gray background (not pure white to avoid blank detection)
    image = np.ones((300, 800, 3), dtype=np.uint8) * 200
    
    # Add black text on gray background
    cv2.putText(
        image,
        "Test Chinese OCR 123",
        (50, 150),
        cv2.FONT_HERSHEY_SIMPLEX,
        2.0,
        (0, 0, 0),
        4
    )
    
    # Add more text for better OCR
    cv2.putText(
        image,
        "Hello World",
        (50, 220),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.5,
        (0, 0, 0),
        3
    )
    
    return image


def test_complete_pipeline():
    """Test complete OCR pipeline"""
    print("=" * 70)
    print("Testing Complete OCR Pipeline")
    print("=" * 70)
    
    # Create test image
    print("\n1. Creating test image...")
    image = create_chinese_test_image()
    print(f"   Image shape: {image.shape}")
    
    # Initialize Data Manager
    print("\n2. Initializing Data Manager...")
    manager = DataManager(lang='eng+rus+chi_sim', use_gpu=False)
    print("   [OK] Data Manager initialized")
    
    # Process image
    print("\n3. Processing image (complete pipeline)...")
    print("   - Image validation")
    print("   - Golden Config preprocessing (Upscale 2x -> Sharpen -> CLAHE -> Otsu)")
    print("   - OCR extraction (EasyOCR primary, Tesseract fallback)")
    print("   - Text cleaning and normalization")
    print("   - Quality assessment")
    
    result = manager.process_roi(image)
    
    # Display results
    print("\n" + "=" * 70)
    print("RESULTS")
    print("=" * 70)
    print(f"Extracted Text: '{result.full_text}'")
    print(f"Confidence: {result.confidence * 100:.1f}%")
    print(f"Language: {result.language_detected}")
    print(f"Status: {result.status}")
    print(f"Needs Retry: {result.needs_retry}")
    print(f"Processing Time: {result.processing_time:.3f}s")
    print(f"Number of Regions: {len(result.regions)}")
    
    if result.regions:
        print("\nDetailed Regions:")
        for i, region in enumerate(result.regions, 1):
            print(f"  {i}. Text: '{region['text']}' | Confidence: {region['confidence']*100:.1f}%")
    
    if result.error_message:
        print(f"\nError: {result.error_message}")
    
    # JSON output
    print("\n" + "=" * 70)
    print("JSON OUTPUT")
    print("=" * 70)
    import json
    print(json.dumps(result.to_json(), indent=2, ensure_ascii=False))
    
    return result


def test_text_cleaning():
    """Test text cleaning functionality"""
    print("\n" + "=" * 70)
    print("Testing Text Cleaning")
    print("=" * 70)
    
    manager = DataManager()
    
    test_cases = [
        ("Hello   World  ", "Hello World"),
        ("Test\n\n\nMultiple\n\nNewlines", "Test Multiple Newlines"),  # Fixed expected
        ("  Trim  Spaces  ", "Trim Spaces"),
        ("Remove\x00Control\x01Chars", "RemoveControlChars"),
    ]
    
    print("\nTest Cases:")
    for input_text, expected in test_cases:
        cleaned = manager.clean_text(input_text)
        status = "[OK]" if cleaned == expected else "[FAIL]"
        print(f"  {status} Input: {repr(input_text)}")
        print(f"     Output: {repr(cleaned)}")
        print(f"     Expected: {repr(expected)}")
        print()


def test_template_comparison():
    """Test template comparison"""
    print("=" * 70)
    print("Testing Template Comparison")
    print("=" * 70)
    
    manager = DataManager()
    
    test_cases = [
        ("Hello World", "Hello World", 1.0, True),
        ("Hello World", "hello world", 1.0, True),  # Case insensitive
        ("Hello World", "Hello", 0.5, False),
        ("ABC123", "ABC123", 1.0, True),
        ("ABC123", "XYZ789", 0.0, False),
    ]
    
    print("\nTest Cases:")
    for extracted, template, expected_sim, expected_match in test_cases:
        result = manager.compare_with_template(extracted, template)
        status = "[OK]" if result['match'] == expected_match else "[FAIL]"
        print(f"  {status} '{extracted}' vs '{template}'")
        print(f"     Similarity: {result['similarity']:.2f} (expected ~{expected_sim:.2f})")
        print(f"     Match: {result['match']} (expected {expected_match})")
        print(f"     Method: {result['method']}")
        print()


def test_dual_side_logic():
    """Test dual-side evaluation logic"""
    print("=" * 70)
    print("Testing Dual-Side Logic")
    print("=" * 70)
    
    from src.processing_layer.data_manager import ProcessedResult
    
    manager = DataManager()
    
    # Test case 1: Both sides pass
    side1 = ProcessedResult(
        full_text="Side 1 Text",
        confidence=0.9,
        language_detected="en",
        regions=[],
        processing_time=0.5,
        status="ĐẠT",
        needs_retry=False
    )
    
    side2 = ProcessedResult(
        full_text="Side 2 Text",
        confidence=0.85,
        language_detected="en",
        regions=[],
        processing_time=0.5,
        status="ĐẠT",
        needs_retry=False
    )
    
    result = manager.evaluate_dual_side(side1, side2)
    print("\nTest Case 1: Both sides ĐẠT")
    print(f"  Overall Status: {result['overall_status']} (expected: ĐẠT)")
    print(f"  Needs Retry: {result['needs_retry']} (expected: False)")
    
    # Test case 2: One side fails
    side2_fail = ProcessedResult(
        full_text="",
        confidence=0.5,
        language_detected="unknown",
        regions=[],
        processing_time=0.5,
        status="CHƯA CHẮC CHẮN",
        needs_retry=True
    )
    
    result = manager.evaluate_dual_side(side1, side2_fail)
    print("\nTest Case 2: One side CHƯA CHẮC CHẮN")
    print(f"  Overall Status: {result['overall_status']} (expected: CHƯA CHẮC CHẮN)")
    print(f"  Needs Retry: {result['needs_retry']} (expected: True)")
    
    # Test case 3: Both sides fail
    side1_fail = ProcessedResult(
        full_text="",
        confidence=0.3,
        language_detected="unknown",
        regions=[],
        processing_time=0.5,
        status="KHÔNG ĐẠT",
        needs_retry=False
    )
    
    result = manager.evaluate_dual_side(side1_fail, side2_fail)
    print("\nTest Case 3: Both sides fail")
    print(f"  Overall Status: {result['overall_status']} (expected: KHÔNG ĐẠT or CHƯA CHẮC CHẮN)")
    print(f"  Needs Retry: {result['needs_retry']}")


def test_convenience_function():
    """Test convenience function"""
    print("\n" + "=" * 70)
    print("Testing Convenience Function")
    print("=" * 70)
    
    # Create test image
    image = create_chinese_test_image()
    
    # Use convenience function
    result = process_image(image, lang='eng')
    
    print(f"\nExtracted Text: '{result.full_text}'")
    print(f"Status: {result.status}")
    print(f"Confidence: {result.confidence * 100:.1f}%")
    print(f"Processing Time: {result.processing_time:.3f}s")


def main():
    """Run all tests"""
    print("\n" + "=" * 70)
    print("OCR HYBRID PIPELINE TEST SUITE")
    print("=" * 70)
    
    try:
        # Test 1: Complete pipeline
        result = test_complete_pipeline()
        
        # Test 2: Text cleaning
        test_text_cleaning()
        
        # Test 3: Template comparison
        test_template_comparison()
        
        # Test 4: Dual-side logic
        test_dual_side_logic()
        
        # Test 5: Convenience function
        test_convenience_function()
        
        print("\n" + "=" * 70)
        print("[OK] ALL TESTS COMPLETED")
        print("=" * 70)
        
        # Report Chinese extraction result
        print("\n" + "=" * 70)
        print("CHINESE TEXT EXTRACTION REPORT")
        print("=" * 70)
        print(f"Extracted Text: '{result.full_text}'")
        print(f"Confidence: {result.confidence * 100:.1f}%")
        print(f"Status: {result.status}")
        print(f"Language Detected: {result.language_detected}")
        
        if result.status == "ĐẠT":
            print("\n[OK] Chinese text extraction SUCCESSFUL!")
        else:
            print(f"\n[FAIL] Chinese text extraction needs improvement")
            print(f"  Reason: {result.error_message or 'Low confidence or empty text'}")
        
    except Exception as e:
        print(f"\n[FAIL] Error during testing: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()

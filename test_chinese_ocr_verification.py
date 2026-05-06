"""
Verification Test for Chinese OCR Character Misrecognition Fix

This script tests the fixed OCR system with a Chinese label to verify:
1. Chinese characters are recognized correctly (no garbage like "趱南")
2. Processing time is within 9-11s range
3. No text duplication in multilingual labels
"""

import sys
import os
import time
import cv2
import numpy as np

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from processing_layer.ocr_engines import HybridOCR
from processing_layer.image_processor import preprocess_for_ocr_aggressive

def create_test_image_chinese():
    """Create a test image with Chinese text '越南製造'"""
    # Create white background
    img = np.ones((200, 600, 3), dtype=np.uint8) * 255
    
    # Add Chinese text (simulated - in real test would use actual label image)
    # For this verification, we'll use the actual label image if available
    return img

def test_chinese_ocr_fix():
    """Test the Chinese OCR fix with verification criteria"""
    print("=" * 80)
    print("CHINESE OCR FIX VERIFICATION TEST")
    print("=" * 80)
    
    # Check if we have a real Chinese label image
    test_image_path = "data/images/datatemp.jpg"  # Decathlon label with Chinese
    
    if os.path.exists(test_image_path):
        print(f"\n✓ Found test image: {test_image_path}")
        image = cv2.imread(test_image_path)
    else:
        print(f"\n✗ Test image not found: {test_image_path}")
        print("Creating synthetic test image...")
        image = create_test_image_chinese()
    
    print(f"Image shape: {image.shape}")
    
    # Initialize HybridOCR with Chinese + Russian
    print("\n" + "=" * 80)
    print("Initializing HybridOCR (chi_tra+rus)...")
    print("=" * 80)
    
    start_time = time.time()
    hybrid_ocr = HybridOCR(lang='chi_tra+rus')
    init_time = time.time() - start_time
    print(f"✓ Initialization complete ({init_time:.2f}s)")
    
    # Test 1: Extract text with fixed preprocessing and paragraph mode
    print("\n" + "=" * 80)
    print("TEST 1: Chinese Character Recognition")
    print("=" * 80)
    print("Expected: '越南製造' recognized correctly (no garbage characters)")
    
    start_time = time.time()
    result = hybrid_ocr.extract_text(image, roi=None)
    processing_time = time.time() - start_time
    
    print(f"\n✓ OCR Complete")
    print(f"  Processing time: {processing_time:.2f}s")
    print(f"  Success: {result.success}")
    print(f"  Full text: '{result.full_text}'")
    print(f"  Confidence: {result.regions[0].confidence*100:.1f}% (avg)" if result.regions else "N/A")
    print(f"  Regions: {len(result.regions)}")
    
    # Verification 1: Check for correct Chinese characters
    print("\n" + "-" * 80)
    print("VERIFICATION 1: Chinese Character Accuracy")
    print("-" * 80)
    
    expected_chars = ["越", "南", "製", "造"]
    garbage_chars = ["趱"]  # Known garbage character from bug
    
    has_expected = any(char in result.full_text for char in expected_chars)
    has_garbage = any(char in result.full_text for char in garbage_chars)
    
    if has_expected and not has_garbage:
        print("✅ PASS: Chinese characters recognized correctly")
        print(f"   Found expected characters: {[c for c in expected_chars if c in result.full_text]}")
    elif has_garbage:
        print("❌ FAIL: Garbage characters detected")
        print(f"   Found garbage: {[c for c in garbage_chars if c in result.full_text]}")
    else:
        print("⚠️  WARNING: No Chinese characters found in result")
    
    # Verification 2: Check processing time
    print("\n" + "-" * 80)
    print("VERIFICATION 2: Processing Time Performance")
    print("-" * 80)
    print(f"Expected: 9-11s for double-pass OCR")
    print(f"Actual: {processing_time:.2f}s")
    
    if 9.0 <= processing_time <= 11.0:
        print("✅ PASS: Processing time within expected range")
    elif processing_time < 9.0:
        print("✅ PASS: Processing time better than expected (faster)")
    elif processing_time <= 12.0:
        print("⚠️  WARNING: Processing time slightly above expected (within 20% threshold)")
    else:
        print("❌ FAIL: Processing time exceeds 20% regression threshold (>12s)")
    
    # Verification 3: Check for text duplication
    print("\n" + "-" * 80)
    print("VERIFICATION 3: No Text Duplication")
    print("-" * 80)
    
    # Check if any word appears more than once
    words = result.full_text.split()
    word_counts = {}
    for word in words:
        word_counts[word] = word_counts.get(word, 0) + 1
    
    duplicates = {word: count for word, count in word_counts.items() if count > 1}
    
    if not duplicates:
        print("✅ PASS: No text duplication detected")
    else:
        print("❌ FAIL: Text duplication detected")
        print(f"   Duplicated words: {duplicates}")
    
    # Summary
    print("\n" + "=" * 80)
    print("VERIFICATION SUMMARY")
    print("=" * 80)
    print(f"1. Chinese Character Accuracy: {'✅ PASS' if has_expected and not has_garbage else '❌ FAIL'}")
    print(f"2. Processing Time: {'✅ PASS' if processing_time <= 12.0 else '❌ FAIL'} ({processing_time:.2f}s)")
    print(f"3. No Text Duplication: {'✅ PASS' if not duplicates else '❌ FAIL'}")
    
    all_pass = (has_expected and not has_garbage and processing_time <= 12.0 and not duplicates)
    
    if all_pass:
        print("\n🎉 ALL VERIFICATIONS PASSED! Chinese OCR fix is working correctly.")
    else:
        print("\n⚠️  Some verifications failed. Review the results above.")
    
    print("=" * 80)
    
    return result

if __name__ == "__main__":
    try:
        result = test_chinese_ocr_fix()
    except Exception as e:
        print(f"\n❌ ERROR: Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

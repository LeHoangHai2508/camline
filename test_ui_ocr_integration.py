"""
Test script to verify UI is using the new Double-Pass OCR engine

This script simulates what happens when user clicks "Process" button in UI
"""

import sys
import cv2
import numpy as np
from pathlib import Path

# Add src to path properly
sys.path.insert(0, str(Path(__file__).parent / 'src'))

from processing_layer.ocr_engines import HybridOCR

def test_ui_ocr_integration():
    """Test that UI is using new Double-Pass OCR"""
    
    print("=" * 70)
    print("UI OCR INTEGRATION TEST - Direct HybridOCR Test")
    print("=" * 70)
    
    # Initialize HybridOCR with Chinese + Russian (same as UI config)
    print("\n1. Initializing HybridOCR with lang='eng+chi_sim+rus'...")
    ocr = HybridOCR(lang='eng+chi_sim+rus', use_gpu=False)
    
    # Create a test image with Russian text
    test_image = np.ones((100, 400, 3), dtype=np.uint8) * 255
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(test_image, "РАЗМЕР", (10, 60), font, 1.5, (0, 0, 0), 2, cv2.LINE_AA)
    
    print(f"2. Test image created: {test_image.shape[1]}x{test_image.shape[0]}")
    print(f"3. Calling HybridOCR.extract_text()...")
    print(f"4. Expected: Double-Pass OCR should be triggered")
    print(f"5. Expected: Russian Cyrillic text should be extracted correctly")
    print()
    
    # Extract text
    result = ocr.extract_text(test_image)
    
    print()
    print("=" * 70)
    print("RESULTS:")
    print("=" * 70)
    print(f"Extracted text: '{result.full_text}'")
    print(f"Text length: {len(result.full_text)} characters")
    print(f"Success: {result.success}")
    print(f"Processing time: {result.processing_time:.3f}s")
    if result.language_detected:
        print(f"Language detected: {result.language_detected}")
    
    # Check if Cyrillic characters are present
    has_cyrillic = any('\u0400' <= char <= '\u04ff' for char in result.full_text)
    print(f"Contains Cyrillic: {has_cyrillic}")
    
    if has_cyrillic:
        print("✓ SUCCESS: Cyrillic characters detected!")
        print("✓ Double-Pass OCR is working!")
    else:
        print("✗ FAILED: No Cyrillic characters detected")
        print("✗ Double-Pass OCR may not be working")
    
    print("=" * 70)
    print("\nCheck the logs above for:")
    print("  - 'DOUBLE-PASS OCR DETECTED'")
    print("  - 'PASS 1: EasyOCR'")
    print("  - 'PASS 2: Tesseract (Russian)'")
    print("  - 'DOUBLE-PASS MERGE COMPLETE'")
    print("=" * 70)

if __name__ == '__main__':
    test_ui_ocr_integration()

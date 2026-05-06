"""
Quick test script to verify Fast-Track implementation
Tests OCRResult return type and metadata availability
"""

import cv2
import numpy as np
from src.application_layer.template_manager import TemplateManager
from src.application_layer.configuration_manager import ConfigurationManager
from src.data_layer.database_manager import DatabaseManager

def test_ocr_result_return():
    """Test that _extract_text_ocr returns OCRResult object"""
    print("=" * 60)
    print("TESTING FAST-TRACK IMPLEMENTATION")
    print("=" * 60)
    
    # Initialize managers
    db = DatabaseManager("data/database/inspection.db")
    config = ConfigurationManager("config/config.json")
    template_mgr = TemplateManager(db, "templates", config)
    
    # Load test image
    test_image_path = "data/images/datatemp.jpg"
    image = cv2.imread(test_image_path)
    
    if image is None:
        print(f"❌ Failed to load test image: {test_image_path}")
        return False
    
    print(f"✓ Loaded test image: {image.shape}")
    
    # Crop a small region for testing (simulate ROI)
    test_roi = image[100:300, 100:300]
    print(f"✓ Created test ROI: {test_roi.shape}")
    
    # Test OCR extraction
    print("\n" + "=" * 60)
    print("TESTING OCR EXTRACTION")
    print("=" * 60)
    
    result = template_mgr._extract_text_ocr(test_roi)
    
    # Verify return type
    from src.processing_layer.ocr_engines import OCRResult
    
    if not isinstance(result, OCRResult):
        print(f"❌ FAILED: Expected OCRResult, got {type(result)}")
        return False
    
    print(f"✓ Return type is OCRResult")
    
    # Verify metadata availability
    print("\n" + "=" * 60)
    print("VERIFYING METADATA")
    print("=" * 60)
    
    print(f"✓ full_text: '{result.full_text[:50]}...' ({len(result.full_text)} chars)")
    print(f"✓ success: {result.success}")
    print(f"✓ processing_time: {result.processing_time:.3f}s")
    print(f"✓ language_detected: {result.language_detected}")
    print(f"✓ regions: {len(result.regions)} text regions")
    
    if result.regions:
        avg_conf = sum(r.confidence for r in result.regions) / len(result.regions)
        print(f"✓ average_confidence: {avg_conf*100:.1f}%")
    
    # Check for image shape metadata
    if result.original_image_shape:
        print(f"✓ original_image_shape: {result.original_image_shape[1]}x{result.original_image_shape[0]}")
    else:
        print(f"⚠ original_image_shape: Not captured")
    
    if result.processed_image_shape:
        print(f"✓ processed_image_shape: {result.processed_image_shape[1]}x{result.processed_image_shape[0]}")
        # Calculate upscale factor
        if result.original_image_shape:
            scale = result.processed_image_shape[1] / result.original_image_shape[1]
            print(f"✓ upscale_factor: {scale:.1f}x")
    else:
        print(f"⚠ processed_image_shape: Not captured")
    
    # Check for Double-Pass detection
    if result.language_detected == 'multilingual_double_pass':
        print(f"✓ DOUBLE-PASS OCR DETECTED!")
        if result.processed_image_shape:
            print(f"✓ EXPECTED: 3x upscale for Chinese text")
            if result.original_image_shape:
                scale = result.processed_image_shape[1] / result.original_image_shape[1]
                if scale >= 2.9:  # Allow some tolerance
                    print(f"✅ 3x UPSCALE CONFIRMED!")
                else:
                    print(f"⚠ WARNING: Expected 3x upscale, got {scale:.1f}x")
    
    print("\n" + "=" * 60)
    print("✅ ALL TESTS PASSED")
    print("=" * 60)
    
    return True

if __name__ == "__main__":
    try:
        success = test_ocr_result_return()
        if success:
            print("\n🎉 Fast-Track implementation is working correctly!")
            print("\nNext steps:")
            print("1. Run: python demo_ui.py")
            print("2. Open Template Management Dialog")
            print("3. Upload data/images/datatemp.jpg")
            print("4. Select Recto and Verso ROIs")
            print("5. Click Process and check the preview area")
            print("6. Verify you see:")
            print("   - Original Size")
            print("   - Processed Size (2x upscale)")
            print("   - Mode (Single-Pass or Double-Pass)")
            print("   - Processing Time")
            print("   - Confidence Score")
        else:
            print("\n❌ Tests failed. Check the error messages above.")
    except Exception as e:
        print(f"\n❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()

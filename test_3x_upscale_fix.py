"""
Test script to verify 3x upscale fix
"""

import cv2
import numpy as np
from src.application_layer.template_manager import TemplateManager
from src.application_layer.configuration_manager import ConfigurationManager
from src.data_layer.database_manager import DatabaseManager

def test_3x_upscale():
    """Test that 3x upscale is being applied and captured"""
    print("=" * 60)
    print("TESTING 3X UPSCALE FIX")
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
    print(f"  Original dimensions: {test_roi.shape[1]}x{test_roi.shape[0]}")
    
    # Test OCR extraction
    print("\n" + "=" * 60)
    print("TESTING OCR EXTRACTION WITH FORCED 3X UPSCALE")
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
    print("VERIFYING 3X UPSCALE METADATA")
    print("=" * 60)
    
    print(f"✓ success: {result.success}")
    print(f"✓ processing_time: {result.processing_time:.3f}s")
    print(f"✓ language_detected: {result.language_detected}")
    
    # Check original image shape
    if result.original_image_shape:
        orig_h, orig_w = result.original_image_shape
        print(f"✓ original_image_shape: {orig_w}x{orig_h}")
    else:
        print(f"❌ original_image_shape: NOT CAPTURED")
        return False
    
    # Check processed image shape
    if result.processed_image_shape:
        proc_h, proc_w = result.processed_image_shape
        print(f"✓ processed_image_shape: {proc_w}x{proc_h}")
        
        # Calculate upscale factor
        scale = proc_w / orig_w
        print(f"✓ upscale_factor: {scale:.1f}x")
        
        # Verify 3x upscale
        if scale >= 2.9:  # Allow some tolerance
            print(f"✅ 3X UPSCALE CONFIRMED!")
            print(f"   Expected: ~{orig_w * 3}x{orig_h * 3}")
            print(f"   Actual: {proc_w}x{proc_h}")
            return True
        else:
            print(f"❌ FAILED: Expected 3x upscale, got {scale:.1f}x")
            print(f"   Expected: ~{orig_w * 3}x{orig_h * 3}")
            print(f"   Actual: {proc_w}x{proc_h}")
            return False
    else:
        print(f"❌ processed_image_shape: NOT CAPTURED")
        return False

if __name__ == "__main__":
    try:
        success = test_3x_upscale()
        print("\n" + "=" * 60)
        if success:
            print("✅ ALL TESTS PASSED - 3X UPSCALE IS WORKING!")
            print("=" * 60)
            print("\nNow run the UI to verify:")
            print("1. python demo_ui.py")
            print("2. Open Template Management Dialog")
            print("3. Upload data/images/datatemp.jpg")
            print("4. Select Verso ROI (Side 2)")
            print("5. Click Process")
            print("6. Check console for 'FORCED: Processed shape' log")
            print("7. Check preview area for '3.0x upscale'")
        else:
            print("❌ TESTS FAILED")
            print("=" * 60)
    except Exception as e:
        print(f"\n❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()

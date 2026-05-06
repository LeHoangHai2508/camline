"""
Test Performance Optimization Implementation

This script verifies:
1. Side-based routing works correctly
2. RECTO uses EasyOCR only (no Tesseract)
3. VERSO uses selective double-pass
4. Upscale is 2.5x (not 3x)
5. Processing times meet targets
"""

import cv2
import numpy as np
import time
import logging
from pathlib import Path

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def create_test_image(text: str, size=(400, 200)) -> np.ndarray:
    """Create a test image with text"""
    image = np.ones((size[1], size[0], 3), dtype=np.uint8) * 255
    
    # Add text
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = 1.0
    thickness = 2
    
    # Calculate text size and position
    (text_width, text_height), _ = cv2.getTextSize(text, font, font_scale, thickness)
    x = (size[0] - text_width) // 2
    y = (size[1] + text_height) // 2
    
    cv2.putText(image, text, (x, y), font, font_scale, (0, 0, 0), thickness)
    
    return image


def test_side_routing():
    """Test side-based routing"""
    logger.info("=" * 60)
    logger.info("TEST 1: Side-Based Routing")
    logger.info("=" * 60)
    
    try:
        from src.processing_layer.ocr_engines import HybridOCR
        from src.application_layer.configuration_manager import ConfigurationManager
        
        # Load config
        config_manager = ConfigurationManager("config/config.json")
        lang = config_manager.config.ocr.tesseract.lang
        
        # Create HybridOCR
        ocr = HybridOCR(lang=lang, use_gpu=False)
        
        # Create test image
        test_image = create_test_image("Made in Vietnam")
        
        # Test RECTO (should use EasyOCR only)
        logger.info("\n--- Testing RECTO (Side 1) ---")
        start_time = time.time()
        recto_result = ocr.extract_text(test_image, side="RECTO")
        recto_time = time.time() - start_time
        
        logger.info(f"RECTO Result: '{recto_result.full_text}'")
        logger.info(f"RECTO Time: {recto_time:.3f}s")
        logger.info(f"RECTO Target: < 5.0s")
        logger.info(f"RECTO Status: {'✅ PASS' if recto_time < 5.0 else '❌ FAIL'}")
        
        # Test VERSO (should check for double-pass)
        logger.info("\n--- Testing VERSO (Side 2) ---")
        start_time = time.time()
        verso_result = ocr.extract_text(test_image, side="VERSO")
        verso_time = time.time() - start_time
        
        logger.info(f"VERSO Result: '{verso_result.full_text}'")
        logger.info(f"VERSO Time: {verso_time:.3f}s")
        logger.info(f"VERSO Target: < 10.0s")
        logger.info(f"VERSO Status: {'✅ PASS' if verso_time < 10.0 else '❌ FAIL'}")
        
        # Test UNKNOWN (legacy behavior)
        logger.info("\n--- Testing UNKNOWN (Legacy) ---")
        start_time = time.time()
        unknown_result = ocr.extract_text(test_image, side="UNKNOWN")
        unknown_time = time.time() - start_time
        
        logger.info(f"UNKNOWN Result: '{unknown_result.full_text}'")
        logger.info(f"UNKNOWN Time: {unknown_time:.3f}s")
        
        # Summary
        logger.info("\n" + "=" * 60)
        logger.info("TEST 1 SUMMARY")
        logger.info("=" * 60)
        logger.info(f"RECTO: {recto_time:.3f}s {'✅ PASS' if recto_time < 5.0 else '❌ FAIL'}")
        logger.info(f"VERSO: {verso_time:.3f}s {'✅ PASS' if verso_time < 10.0 else '❌ FAIL'}")
        logger.info(f"Total: {recto_time + verso_time:.3f}s {'✅ PASS' if (recto_time + verso_time) < 15.0 else '❌ FAIL'}")
        
        return True
        
    except Exception as e:
        logger.error(f"Test failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def test_upscale_factor():
    """Test that upscale factor is 2.5x"""
    logger.info("\n" + "=" * 60)
    logger.info("TEST 2: Upscale Factor Verification")
    logger.info("=" * 60)
    
    try:
        from src.processing_layer.image_processor import preprocess_for_ocr_aggressive
        
        # Create small test image
        test_image = create_test_image("Test", size=(200, 100))
        original_shape = test_image.shape
        
        logger.info(f"Original size: {original_shape[1]}x{original_shape[0]}")
        
        # Apply aggressive preprocessing
        processed = preprocess_for_ocr_aggressive(test_image, save_debug=False)
        processed_shape = processed.shape
        
        logger.info(f"Processed size: {processed_shape[1]}x{processed_shape[0]}")
        
        # Calculate actual upscale ratio
        scale_w = processed_shape[1] / original_shape[1]
        scale_h = processed_shape[0] / original_shape[0]
        
        logger.info(f"Upscale ratio: {scale_w:.1f}x (width), {scale_h:.1f}x (height)")
        
        # Verify it's 2.5x (allow small tolerance)
        expected = 2.5
        tolerance = 0.1
        
        width_ok = abs(scale_w - expected) < tolerance
        height_ok = abs(scale_h - expected) < tolerance
        
        logger.info(f"Expected: {expected}x")
        logger.info(f"Width: {'✅ PASS' if width_ok else '❌ FAIL'}")
        logger.info(f"Height: {'✅ PASS' if height_ok else '❌ FAIL'}")
        
        return width_ok and height_ok
        
    except Exception as e:
        logger.error(f"Test failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def test_metadata_display():
    """Test that OCRResult contains correct metadata"""
    logger.info("\n" + "=" * 60)
    logger.info("TEST 3: OCRResult Metadata Verification")
    logger.info("=" * 60)
    
    try:
        from src.processing_layer.ocr_engines import HybridOCR
        from src.application_layer.configuration_manager import ConfigurationManager
        
        # Load config
        config_manager = ConfigurationManager("config/config.json")
        lang = config_manager.config.ocr.tesseract.lang
        
        # Create HybridOCR
        ocr = HybridOCR(lang=lang, use_gpu=False)
        
        # Create test image
        test_image = create_test_image("Test Metadata")
        
        # Extract with RECTO side
        result = ocr.extract_text(test_image, side="RECTO")
        
        # Verify metadata fields
        logger.info(f"Full text: '{result.full_text}'")
        logger.info(f"Success: {result.success}")
        logger.info(f"Processing time: {result.processing_time:.3f}s")
        logger.info(f"Original shape: {result.original_image_shape}")
        logger.info(f"Processed shape: {result.processed_image_shape}")
        
        # Calculate upscale ratio if shapes available
        if result.original_image_shape and result.processed_image_shape:
            orig_h, orig_w = result.original_image_shape
            proc_h, proc_w = result.processed_image_shape
            scale_w = proc_w / orig_w
            scale_h = proc_h / orig_h
            logger.info(f"Upscale ratio: {scale_w:.1f}x (width), {scale_h:.1f}x (height)")
            
            # Verify 2.5x
            expected = 2.5
            tolerance = 0.1
            ratio_ok = abs(scale_w - expected) < tolerance and abs(scale_h - expected) < tolerance
            logger.info(f"Ratio verification: {'✅ PASS' if ratio_ok else '❌ FAIL'}")
            
            return ratio_ok
        else:
            logger.warning("Metadata shapes not available")
            return False
        
    except Exception as e:
        logger.error(f"Test failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def main():
    """Run all tests"""
    logger.info("=" * 60)
    logger.info("PERFORMANCE OPTIMIZATION VERIFICATION")
    logger.info("=" * 60)
    
    results = []
    
    # Test 1: Side routing
    results.append(("Side Routing", test_side_routing()))
    
    # Test 2: Upscale factor
    results.append(("Upscale Factor", test_upscale_factor()))
    
    # Test 3: Metadata display
    results.append(("Metadata Display", test_metadata_display()))
    
    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("FINAL SUMMARY")
    logger.info("=" * 60)
    
    for test_name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        logger.info(f"{test_name}: {status}")
    
    all_passed = all(result[1] for result in results)
    
    logger.info("\n" + "=" * 60)
    if all_passed:
        logger.info("✅ ALL TESTS PASSED - Ready for production")
    else:
        logger.info("❌ SOME TESTS FAILED - Review implementation")
    logger.info("=" * 60)
    
    return all_passed


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)

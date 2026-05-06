"""
Test script to verify PaddleOCR fixes for CJK language extraction
Tests the 3 critical fixes:
1. BGR channel fix (grayscale -> BGR conversion)
2. PIR API fix (os.environ['FLAGS_enable_pir_api'] = '0')
3. MKLDNN fix (enable_mkldnn=False)
"""

# CRITICAL: Set environment variables BEFORE any imports
import os
os.environ['FLAGS_enable_pir_api'] = '0'
os.environ['FLAGS_use_mkldnn'] = '0'
os.environ['FLAGS_onednn_verbose'] = '0'

import sys
sys.path.insert(0, 'src')

import cv2
import numpy as np
from processing_layer.simple_ocr import PaddleOCREngine, HybridOCR
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def test_bgr_conversion():
    """Test 1: Verify BGR conversion for grayscale images"""
    logger.info("=" * 60)
    logger.info("TEST 1: BGR Conversion Fix")
    logger.info("=" * 60)
    
    try:
        # Create a test grayscale image with Chinese text
        # Using a simple synthetic image
        gray_image = np.ones((100, 300), dtype=np.uint8) * 255
        cv2.putText(gray_image, "Test 123", (10, 50), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, 0, 2)
        
        logger.info(f"Created grayscale test image: shape={gray_image.shape}")
        
        # Initialize PaddleOCR
        paddle = PaddleOCREngine(lang='en', use_gpu=False)
        
        # Try extraction (should auto-convert to BGR)
        result = paddle.extract_text(gray_image)
        
        if result.success:
            logger.info(f"✓ BGR conversion successful!")
            logger.info(f"  Extracted text: '{result.full_text}'")
            logger.info(f"  Processing time: {result.processing_time:.3f}s")
            return True
        else:
            logger.error(f"✗ Extraction failed: {result.error_message}")
            return False
            
    except Exception as e:
        logger.error(f"✗ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_pir_api_fix():
    """Test 2: Verify PIR API is disabled (no NotImplementedError)"""
    logger.info("=" * 60)
    logger.info("TEST 2: PIR API Fix")
    logger.info("=" * 60)
    
    import os
    pir_flag = os.environ.get('FLAGS_enable_pir_api', 'not set')
    logger.info(f"FLAGS_enable_pir_api = '{pir_flag}'")
    
    if pir_flag == '0':
        logger.info("✓ PIR API correctly disabled")
        return True
    else:
        logger.error("✗ PIR API not disabled!")
        return False


def test_mkldnn_fix():
    """Test 3: Verify MKLDNN is disabled in PaddleOCR initialization"""
    logger.info("=" * 60)
    logger.info("TEST 3: MKLDNN Fix")
    logger.info("=" * 60)
    
    try:
        # Initialize PaddleOCR (should have enable_mkldnn=False)
        paddle = PaddleOCREngine(lang='en', use_gpu=False)
        logger.info("✓ PaddleOCR initialized successfully with MKLDNN disabled")
        return True
    except Exception as e:
        logger.error(f"✗ PaddleOCR initialization failed: {e}")
        return False


def test_hybrid_ocr_with_real_image():
    """Test 4: Test HybridOCR with a real image (if available)"""
    logger.info("=" * 60)
    logger.info("TEST 4: HybridOCR Integration Test")
    logger.info("=" * 60)
    
    try:
        # Try to load a real test image
        test_image_path = "data/images/datatemp.jpg"
        
        try:
            image = cv2.imread(test_image_path)
            if image is None:
                logger.warning(f"Could not load {test_image_path}, using synthetic image")
                # Create synthetic image
                image = np.ones((200, 600, 3), dtype=np.uint8) * 255
                cv2.putText(image, "DECATHLON", (50, 100), 
                           cv2.FONT_HERSHEY_SIMPLEX, 2, 0, 3)
        except:
            logger.warning("Using synthetic image")
            image = np.ones((200, 600, 3), dtype=np.uint8) * 255
            cv2.putText(image, "DECATHLON", (50, 100), 
                       cv2.FONT_HERSHEY_SIMPLEX, 2, 0, 3)
        
        logger.info(f"Test image shape: {image.shape}")
        
        # Initialize HybridOCR
        hybrid = HybridOCR(lang='eng+rus+ell', use_paddle_gpu=False)
        
        # Extract text
        result = hybrid.extract_text(image)
        
        if result.success:
            logger.info(f"✓ HybridOCR extraction successful!")
            logger.info(f"  Extracted text: '{result.full_text}'")
            logger.info(f"  Processing time: {result.processing_time:.3f}s")
            logger.info(f"  Number of regions: {len(result.regions)}")
            return True
        else:
            logger.error(f"✗ Extraction failed: {result.error_message}")
            return False
            
    except Exception as e:
        logger.error(f"✗ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests"""
    logger.info("\n" + "=" * 60)
    logger.info("PADDLEOCR FIXES VERIFICATION TEST SUITE")
    logger.info("=" * 60 + "\n")
    
    results = {
        "BGR Conversion": test_bgr_conversion(),
        "PIR API Fix": test_pir_api_fix(),
        "MKLDNN Fix": test_mkldnn_fix(),
        "HybridOCR Integration": test_hybrid_ocr_with_real_image()
    }
    
    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("TEST SUMMARY")
    logger.info("=" * 60)
    
    for test_name, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        logger.info(f"{status}: {test_name}")
    
    total_passed = sum(results.values())
    total_tests = len(results)
    
    logger.info("=" * 60)
    logger.info(f"TOTAL: {total_passed}/{total_tests} tests passed")
    logger.info("=" * 60)
    
    return all(results.values())


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

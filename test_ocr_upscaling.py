"""
Quick test script to verify OCR upscaling fix for small ROIs
"""

import os
# CRITICAL: Set PaddleOCR environment variables BEFORE any imports
os.environ['FLAGS_enable_pir_api'] = '0'
os.environ['FLAGS_onednn_verbose'] = '0'
os.environ['FLAGS_use_mkldnn'] = '0'

import cv2
import numpy as np
from src.processing_layer.simple_ocr import SimpleOCR, HybridOCR
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def test_small_roi_ocr():
    """Test OCR on a small ROI (simulating 200px width Decathlon label)"""
    
    print("=" * 80)
    print("Testing OCR Upscaling Fix for Small ROIs")
    print("=" * 80)
    
    # Load test image
    test_image_path = "data/images/datatemp.jpg"
    
    try:
        image = cv2.imread(test_image_path)
        if image is None:
            print(f"❌ Could not load test image: {test_image_path}")
            return
        
        print(f"✓ Loaded test image: {image.shape}")
        
        # Simulate small ROI (200px width)
        h, w = image.shape[:2]
        
        # Extract a small region (Side 1 area - left side)
        roi_x = 50
        roi_y = 100
        roi_w = 200  # Small width - this was the problem!
        roi_h = 150
        
        small_roi = image[roi_y:roi_y+roi_h, roi_x:roi_x+roi_w]
        
        print(f"\n📏 Small ROI size: {small_roi.shape} (width={roi_w}px)")
        print("   This simulates the Decathlon label Side 1 ROI")
        
        # Save ROI for inspection
        cv2.imwrite("temp/test_small_roi.jpg", small_roi)
        print(f"✓ Saved ROI to: temp/test_small_roi.jpg")
        
        # Test with HybridOCR
        print("\n" + "=" * 80)
        print("Testing HybridOCR (Tesseract + PaddleOCR fallback)")
        print("=" * 80)
        
        ocr = HybridOCR(lang='eng+rus+ell')
        result = ocr.extract_text(small_roi)
        
        print(f"\n📝 Extracted Text: '{result.full_text}'")
        print(f"✓ Success: {result.success}")
        print(f"⏱️  Processing Time: {result.processing_time:.3f}s")
        
        if result.regions:
            avg_conf = sum(r.confidence for r in result.regions) / len(result.regions)
            print(f"📊 Average Confidence: {avg_conf*100:.1f}%")
            print(f"📦 Regions detected: {len(result.regions)}")
            
            for i, region in enumerate(result.regions[:5]):  # Show first 5
                print(f"   Region {i+1}: '{region.text}' (conf: {region.confidence*100:.1f}%)")
        
        print("\n" + "=" * 80)
        print("Check temp/debug_ocr/ for preprocessing steps")
        print("=" * 80)
        
        # Also test with original SimpleOCR for comparison
        print("\n" + "=" * 80)
        print("Testing SimpleOCR (now uses HybridOCR internally)")
        print("=" * 80)
        
        simple_ocr = SimpleOCR()
        text = simple_ocr.extract_text(small_roi)
        
        print(f"\n📝 Extracted Text: '{text}'")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_small_roi_ocr()

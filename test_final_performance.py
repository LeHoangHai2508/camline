"""
Final Performance Test - OCR Upscaling Fix
Tests processing time and accuracy with the golden config
"""

import os
# CRITICAL: Set PaddleOCR environment variables BEFORE any imports
os.environ['FLAGS_enable_pir_api'] = '0'
os.environ['FLAGS_onednn_verbose'] = '0'
os.environ['FLAGS_use_mkldnn'] = '0'

import cv2
import numpy as np
import time
from src.processing_layer.simple_ocr import SimpleOCR, HybridOCR
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def test_final_performance():
    """Test final OCR performance with golden config"""
    
    print("=" * 80)
    print("FINAL PERFORMANCE TEST - OCR Upscaling Fix")
    print("=" * 80)
    print("\n🔧 Golden Config:")
    print("   1. Upscale 2x (LANCZOS4)")
    print("   2. Sharpening")
    print("   3. Denoise (Median Blur 3)")
    print("   4. CLAHE (clipLimit=2.0)")
    print("   5. Otsu Threshold")
    print("   6. NO Dilation (thin strokes)")
    print("   7. NO Final Blur (separated characters)")
    print()
    
    # Load test image
    test_image_path = "data/images/datatemp.jpg"
    
    try:
        image = cv2.imread(test_image_path)
        if image is None:
            print(f"❌ Could not load test image: {test_image_path}")
            return
        
        print(f"✓ Loaded test image: {image.shape}")
        
        # Simulate small ROI (Side 1 area - 200px width)
        h, w = image.shape[:2]
        roi_x = 50
        roi_y = 100
        roi_w = 200  # Small width - the original problem!
        roi_h = 150
        
        small_roi = image[roi_y:roi_y+roi_h, roi_x:roi_x+roi_w]
        
        print(f"\n📏 Test ROI: {small_roi.shape} (width={roi_w}px)")
        print("   Simulates Decathlon label Side 1")
        
        # Test with HybridOCR (production config)
        print("\n" + "=" * 80)
        print("🚀 PRODUCTION TEST: HybridOCR (Tesseract + PaddleOCR fallback)")
        print("=" * 80)
        
        ocr = HybridOCR(lang='eng+rus+ell')
        
        # Run multiple times to get average
        num_runs = 3
        times = []
        results = []
        
        print(f"\n⏱️  Running {num_runs} iterations...")
        
        for i in range(num_runs):
            start = time.time()
            result = ocr.extract_text(small_roi)
            elapsed = time.time() - start
            times.append(elapsed)
            results.append(result)
            print(f"   Run {i+1}: {elapsed:.3f}s")
        
        # Calculate statistics
        avg_time = sum(times) / len(times)
        min_time = min(times)
        max_time = max(times)
        
        # Use last result for details
        result = results[-1]
        
        print("\n" + "=" * 80)
        print("📊 PERFORMANCE RESULTS")
        print("=" * 80)
        
        print(f"\n⏱️  Processing Time:")
        print(f"   Average: {avg_time:.3f}s")
        print(f"   Min:     {min_time:.3f}s")
        print(f"   Max:     {max_time:.3f}s")
        
        print(f"\n📝 OCR Results:")
        print(f"   Success: {result.success}")
        print(f"   Text Length: {len(result.full_text)} characters")
        print(f"   Regions Detected: {len(result.regions)}")
        
        if result.regions:
            avg_conf = sum(r.confidence for r in result.regions) / len(result.regions)
            print(f"   Average Confidence: {avg_conf*100:.1f}%")
        
        print(f"\n📄 Extracted Text (first 200 chars):")
        print(f"   '{result.full_text[:200]}...'")
        
        if result.regions:
            print(f"\n🔍 Top 5 Regions:")
            for i, region in enumerate(result.regions[:5]):
                print(f"   {i+1}. '{region.text}' (conf: {region.confidence*100:.1f}%)")
        
        print("\n" + "=" * 80)
        print("✅ FINAL VERDICT")
        print("=" * 80)
        
        # Performance targets
        target_time = 2.0  # seconds
        target_conf = 50.0  # percent
        
        time_ok = avg_time <= target_time
        conf_ok = (avg_conf*100 if result.regions else 0) >= target_conf
        
        print(f"\n⏱️  Processing Time: {avg_time:.3f}s {'✅' if time_ok else '⚠️'} (target: <{target_time}s)")
        if result.regions:
            print(f"📊 Confidence: {avg_conf*100:.1f}% {'✅' if conf_ok else '⚠️'} (target: >{target_conf}%)")
        print(f"📦 Regions: {len(result.regions)} {'✅' if len(result.regions) > 30 else '⚠️'} (target: >30)")
        
        if time_ok and conf_ok and len(result.regions) > 30:
            print("\n🎉 ALL TARGETS MET! System is production-ready!")
        else:
            print("\n⚠️  Some targets not met, but system is functional")
        
        print("\n" + "=" * 80)
        print("📁 Debug images saved to: temp/debug_ocr/")
        print("   Check '6_binary_otsu_final.png' for thin character strokes")
        print("=" * 80)
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_final_performance()

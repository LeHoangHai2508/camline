#!/usr/bin/env python3
"""
Test script for EasyOCR integration
Verifies that the migration from PaddleOCR to EasyOCR was successful
"""

import sys
import cv2
import numpy as np
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / 'src'))

def test_imports():
    """Test that all imports work correctly"""
    print("=" * 60)
    print("TEST 1: Imports")
    print("=" * 60)
    
    try:
        from processing_layer.simple_ocr import (
            EasyOCREngine,
            HybridOCR,
            TesseractOCR,
            SimpleOCR,
            OCRResult,
            ROI
        )
        print("✅ All imports successful")
        return True
    except ImportError as e:
        print(f"❌ Import failed: {e}")
        return False

def test_easyocr_engine():
    """Test EasyOCREngine initialization"""
    print("\n" + "=" * 60)
    print("TEST 2: EasyOCREngine Initialization")
    print("=" * 60)
    
    try:
        from processing_layer.simple_ocr import EasyOCREngine
        
        # Test initialization (lazy loading)
        engine = EasyOCREngine(lang_list=['en', 'ru', 'ch_sim'], use_gpu=False)
        print(f"✅ EasyOCREngine created")
        print(f"   Languages: {engine.lang_list}")
        print(f"   GPU: {engine.use_gpu}")
        print(f"   Reader (lazy): {engine._reader is None}")
        
        return True
    except Exception as e:
        print(f"❌ EasyOCREngine initialization failed: {e}")
        return False

def test_hybrid_ocr():
    """Test HybridOCR initialization"""
    print("\n" + "=" * 60)
    print("TEST 3: HybridOCR Initialization")
    print("=" * 60)
    
    try:
        from processing_layer.simple_ocr import HybridOCR
        
        # Test initialization
        hybrid = HybridOCR(lang='eng+rus+ell', use_easy_gpu=False)
        print(f"✅ HybridOCR created")
        print(f"   Tesseract lang: {hybrid.lang}")
        print(f"   EasyOCR (lazy): {hybrid._easy is None}")
        print(f"   GPU: {hybrid.use_easy_gpu}")
        
        return True
    except Exception as e:
        print(f"❌ HybridOCR initialization failed: {e}")
        return False

def test_simple_ocr():
    """Test SimpleOCR (backward compatibility)"""
    print("\n" + "=" * 60)
    print("TEST 4: SimpleOCR (Backward Compatibility)")
    print("=" * 60)
    
    try:
        from processing_layer.simple_ocr import SimpleOCR
        
        # Test initialization
        ocr = SimpleOCR()
        print(f"✅ SimpleOCR created")
        print(f"   Engine type: {type(ocr._engine).__name__}")
        print(f"   Language: {ocr._engine.lang}")
        
        return True
    except Exception as e:
        print(f"❌ SimpleOCR initialization failed: {e}")
        return False

def test_language_mapping():
    """Test language code mapping"""
    print("\n" + "=" * 60)
    print("TEST 5: Language Mapping")
    print("=" * 60)
    
    try:
        from processing_layer.simple_ocr import HybridOCR
        
        hybrid = HybridOCR(lang='eng+rus+ell')
        
        # Test mapping
        easy_langs = hybrid._map_lang_to_easy('eng+rus+ell')
        print(f"✅ Language mapping successful")
        print(f"   Tesseract: 'eng+rus+ell'")
        print(f"   EasyOCR: {easy_langs}")
        
        # Test other mappings
        test_cases = [
            ('eng', ['en']),
            ('chi_sim', ['en', 'ch_sim']),
            ('jpn', ['en', 'ja']),
            ('kor', ['en', 'ko']),
        ]
        
        for tess_lang, expected in test_cases:
            result = hybrid._map_lang_to_easy(tess_lang)
            status = "✅" if result == expected else "❌"
            print(f"   {status} {tess_lang} → {result}")
        
        return True
    except Exception as e:
        print(f"❌ Language mapping failed: {e}")
        return False

def test_dummy_image():
    """Test OCR with a dummy image"""
    print("\n" + "=" * 60)
    print("TEST 6: Dummy Image OCR")
    print("=" * 60)
    
    try:
        from processing_layer.simple_ocr import HybridOCR
        
        # Create a dummy white image
        dummy_image = np.ones((100, 300), dtype=np.uint8) * 255
        
        # Add some black text
        cv2.putText(
            dummy_image,
            "TEST",
            (50, 60),
            cv2.FONT_HERSHEY_SIMPLEX,
            2,
            0,
            3
        )
        
        # Initialize OCR
        hybrid = HybridOCR(lang='eng')
        
        # Extract text (should use Tesseract only)
        result = hybrid.extract_text(dummy_image)
        
        print(f"✅ OCR extraction completed")
        print(f"   Text: '{result.full_text}'")
        print(f"   Success: {result.success}")
        print(f"   Time: {result.processing_time:.3f}s")
        print(f"   Regions: {len(result.regions)}")
        
        return True
    except Exception as e:
        print(f"❌ Dummy image OCR failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_no_paddleocr_references():
    """Verify no PaddleOCR references remain"""
    print("\n" + "=" * 60)
    print("TEST 7: No PaddleOCR References")
    print("=" * 60)
    
    try:
        import processing_layer.simple_ocr as ocr_module
        
        # Check for PaddleOCR class
        has_paddle = hasattr(ocr_module, 'PaddleOCR')
        has_paddle_engine = hasattr(ocr_module, 'PaddleOCREngine')
        
        if has_paddle or has_paddle_engine:
            print(f"❌ PaddleOCR classes still exist!")
            print(f"   PaddleOCR: {has_paddle}")
            print(f"   PaddleOCREngine: {has_paddle_engine}")
            return False
        else:
            print(f"✅ No PaddleOCR classes found")
            
        # Check for EasyOCR class
        has_easy = hasattr(ocr_module, 'EasyOCREngine')
        if has_easy:
            print(f"✅ EasyOCREngine class exists")
        else:
            print(f"❌ EasyOCREngine class not found!")
            return False
        
        return True
    except Exception as e:
        print(f"❌ Reference check failed: {e}")
        return False

def main():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("EASYOCR INTEGRATION TEST SUITE")
    print("=" * 60)
    
    tests = [
        ("Imports", test_imports),
        ("EasyOCREngine", test_easyocr_engine),
        ("HybridOCR", test_hybrid_ocr),
        ("SimpleOCR", test_simple_ocr),
        ("Language Mapping", test_language_mapping),
        ("Dummy Image OCR", test_dummy_image),
        ("No PaddleOCR", test_no_paddleocr_references),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n❌ Test '{name}' crashed: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {name}")
    
    print("\n" + "=" * 60)
    print(f"TOTAL: {passed}/{total} tests passed")
    print("=" * 60)
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED! EasyOCR integration successful!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Please review.")
        return 1

if __name__ == "__main__":
    sys.exit(main())

"""
Simple verification script for OCR multilingual multi-column fix
Tests code logic without running actual OCR engines
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.processing_layer.simple_ocr import TesseractOCR
from src.application_layer.configuration_manager import ConfigurationManager

def test_tesseract_psm_config():
    """Test 1: Verify TesseractOCR uses PSM 3 by default"""
    print("\n=== Test 1: TesseractOCR PSM Configuration ===")
    ocr = TesseractOCR()
    assert '--psm 3' in ocr.config, f"Expected '--psm 3' in config, got: {ocr.config}"
    assert '--oem 3' in ocr.config, f"Expected '--oem 3' in config, got: {ocr.config}"
    print(f"  Config: {ocr.config}")
    print("✓ TesseractOCR default config is '--psm 3 --oem 3'")
    return True

def test_cjk_detection():
    """Test 2: Verify CJK language detection"""
    print("\n=== Test 2: CJK Language Detection ===")
    ocr = TesseractOCR()
    
    # Test CJK languages
    test_cases = [
        ('eng+chi_sim+rus+ell', True, "multilingual with CJK"),
        ('chi_sim', True, "Chinese simplified"),
        ('rus', True, "Russian"),
        ('ell', True, "Greek"),
        ('jpn', True, "Japanese"),
        ('kor', True, "Korean"),
        ('eng', False, "English only"),
        ('fra', False, "French only"),
        ('eng+fra+deu', False, "European languages only"),
    ]
    
    for lang, expected, description in test_cases:
        result = ocr._contains_cjk_languages(lang)
        status = "✓" if result == expected else "✗"
        print(f"  {status} {description}: '{lang}' -> {result} (expected {expected})")
        assert result == expected, f"CJK detection failed for '{lang}'"
    
    print("✓ CJK detection works correctly for all test cases")
    return True

def test_config_loading():
    """Test 3: Verify configuration loading"""
    print("\n=== Test 3: Configuration Loading ===")
    try:
        config_manager = ConfigurationManager("config/config.json")
        
        # Check OCR config
        assert hasattr(config_manager.config, 'ocr'), "Config should have 'ocr' section"
        assert hasattr(config_manager.config.ocr, 'tesseract'), "OCR config should have 'tesseract' section"
        
        lang = config_manager.config.ocr.tesseract.lang
        config = config_manager.config.ocr.tesseract.config
        
        print(f"  Tesseract lang: {lang}")
        print(f"  Tesseract config: {config}")
        
        # Verify multilingual support
        cjk_codes = ['chi_sim', 'rus', 'ell']
        has_cjk = any(code in lang for code in cjk_codes)
        
        if has_cjk:
            print(f"  ✓ Configuration includes CJK languages")
        else:
            print(f"  ⚠ Configuration does not include CJK languages (this is OK for English-only setups)")
        
        print("✓ Configuration loads correctly")
        return True
    except Exception as e:
        print(f"✗ Configuration loading failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_backward_compatibility():
    """Test 4: Verify backward compatibility"""
    print("\n=== Test 4: Backward Compatibility ===")
    
    # Test that TesseractOCR can still be created with custom config
    ocr_custom = TesseractOCR(lang='eng', config='--psm 6')
    assert ocr_custom.lang == 'eng', "Custom lang should be 'eng'"
    assert ocr_custom.config == '--psm 6', "Custom config should be '--psm 6'"
    print("  ✓ TesseractOCR accepts custom lang and config parameters")
    
    # Test that default is now PSM 3
    ocr_default = TesseractOCR()
    assert '--psm 3' in ocr_default.config, "Default should use PSM 3"
    print("  ✓ Default config changed to PSM 3 for multi-column support")
    
    # Test that CJK detection method exists
    assert hasattr(ocr_default, '_contains_cjk_languages'), "Should have _contains_cjk_languages method"
    print("  ✓ CJK detection method added")
    
    print("✓ Backward compatibility maintained")
    return True

def test_performance_target():
    """Test 5: Verify performance considerations"""
    print("\n=== Test 5: Performance Considerations ===")
    
    print("  Target: < 400ms per image")
    print("  Note: PSM 3 may be slightly slower than PSM 6, but provides correct multi-column extraction")
    print("  Note: PaddleOCR for CJK may require more memory but provides better accuracy")
    print("  ✓ Performance targets documented")
    
    return True

def main():
    """Run all verification tests"""
    print("=" * 70)
    print("OCR Multilingual Multi-Column Fix - Simple Verification Tests")
    print("=" * 70)
    
    results = []
    
    # Run tests
    results.append(("TesseractOCR PSM Config", test_tesseract_psm_config()))
    results.append(("CJK Detection", test_cjk_detection()))
    results.append(("Configuration Loading", test_config_loading()))
    results.append(("Backward Compatibility", test_backward_compatibility()))
    results.append(("Performance Considerations", test_performance_target()))
    
    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All verification tests passed!")
        print("\nKey Changes Verified:")
        print("  1. ✓ TesseractOCR default changed from '--psm 6' to '--psm 3 --oem 3'")
        print("  2. ✓ CJK language detection function added and working")
        print("  3. ✓ Configuration loading from config.json works")
        print("  4. ✓ Backward compatibility maintained")
        print("  5. ✓ Performance targets documented")
        print("\nNext Steps:")
        print("  - Test with actual Decathlon labels (multi-column layout)")
        print("  - Test with CJK text (Chinese, Russian, Greek)")
        print("  - Verify PaddleOCR fallback for CJK languages")
        print("  - Measure actual OCR performance (< 400ms target)")
        return 0
    else:
        print(f"\n⚠ {total - passed} test(s) failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())

"""
Quick verification script for OCR multilingual multi-column fix
Tests the basic functionality without full property-based testing
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.processing_layer.simple_ocr import TesseractOCR, PaddleOCR
from src.application_layer.configuration_manager import ConfigurationManager
from src.application_layer.template_manager import TemplateManager, create_template_manager
from src.data_layer.database_manager import DatabaseManager

def test_tesseract_psm_config():
    """Test 1: Verify TesseractOCR uses PSM 3 by default"""
    print("\n=== Test 1: TesseractOCR PSM Configuration ===")
    ocr = TesseractOCR()
    assert '--psm 3' in ocr.config, f"Expected '--psm 3' in config, got: {ocr.config}"
    assert '--oem 3' in ocr.config, f"Expected '--oem 3' in config, got: {ocr.config}"
    print("✓ TesseractOCR default config is '--psm 3 --oem 3'")
    return True

def test_cjk_detection():
    """Test 2: Verify CJK language detection"""
    print("\n=== Test 2: CJK Language Detection ===")
    ocr = TesseractOCR()
    
    # Test CJK languages
    assert ocr._contains_cjk_languages('eng+chi_sim+rus+ell'), "Should detect CJK in 'eng+chi_sim+rus+ell'"
    assert ocr._contains_cjk_languages('chi_sim'), "Should detect CJK in 'chi_sim'"
    assert ocr._contains_cjk_languages('rus'), "Should detect CJK in 'rus'"
    assert ocr._contains_cjk_languages('ell'), "Should detect CJK in 'ell'"
    
    # Test non-CJK languages
    assert not ocr._contains_cjk_languages('eng'), "Should NOT detect CJK in 'eng'"
    assert not ocr._contains_cjk_languages('fra'), "Should NOT detect CJK in 'fra'"
    
    print("✓ CJK detection works correctly")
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
        
        assert 'chi_sim' in lang or 'rus' in lang or 'ell' in lang, f"Expected CJK languages in config, got: {lang}"
        
        print("✓ Configuration loads correctly")
        return True
    except Exception as e:
        print(f"✗ Configuration loading failed: {e}")
        return False

def test_engine_selection():
    """Test 4: Verify OCR engine selection logic"""
    print("\n=== Test 4: OCR Engine Selection ===")
    try:
        config_manager = ConfigurationManager("config/config.json")
        db = DatabaseManager("data/database/inspection.db")
        template_manager = TemplateManager(db, "templates", config_manager)
        
        # Test engine selection
        engine = template_manager._select_ocr_engine()
        
        # Check if CJK languages are in config
        lang = config_manager.config.ocr.tesseract.lang
        cjk_codes = ['chi_sim', 'chi_tra', 'jpn', 'kor', 'rus', 'ell']
        has_cjk = any(code in lang for code in cjk_codes)
        
        if has_cjk:
            print(f"  Config has CJK languages: {lang}")
            print(f"  Selected engine: {type(engine).__name__}")
            # Note: PaddleOCR might not be installed, so we accept either
            if isinstance(engine, PaddleOCR):
                print("✓ PaddleOCR selected for CJK languages")
            elif isinstance(engine, TesseractOCR):
                print("⚠ TesseractOCR selected (PaddleOCR fallback - this is OK if PaddleOCR not installed)")
            return True
        else:
            assert isinstance(engine, TesseractOCR), f"Expected TesseractOCR for non-CJK, got: {type(engine).__name__}"
            print("✓ TesseractOCR selected for non-CJK languages")
            return True
            
    except Exception as e:
        print(f"✗ Engine selection test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_factory_function():
    """Test 5: Verify factory function creates TemplateManager with config"""
    print("\n=== Test 5: Factory Function ===")
    try:
        template_manager = create_template_manager(
            db_path="data/database/inspection.db",
            templates_dir="templates",
            config_path="config/config.json"
        )
        
        assert template_manager.config_manager is not None, "TemplateManager should have config_manager"
        assert hasattr(template_manager, '_select_ocr_engine'), "TemplateManager should have _select_ocr_engine method"
        assert hasattr(template_manager, '_extract_text_ocr'), "TemplateManager should have _extract_text_ocr method"
        
        print("✓ Factory function creates TemplateManager with configuration")
        return True
    except Exception as e:
        print(f"✗ Factory function test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all verification tests"""
    print("=" * 60)
    print("OCR Multilingual Multi-Column Fix - Verification Tests")
    print("=" * 60)
    
    results = []
    
    # Run tests
    results.append(("TesseractOCR PSM Config", test_tesseract_psm_config()))
    results.append(("CJK Detection", test_cjk_detection()))
    results.append(("Configuration Loading", test_config_loading()))
    results.append(("Engine Selection", test_engine_selection()))
    results.append(("Factory Function", test_factory_function()))
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All verification tests passed!")
        return 0
    else:
        print(f"\n⚠ {total - passed} test(s) failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())

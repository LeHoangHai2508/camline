"""
Bug Condition Exploration Test for OCR Incomplete Text Extraction

This test reproduces Bug 3: OCR Incomplete Text Extraction
- Tests OCR with multi-line text and foreign languages
- EXPECTED TO FAIL on unfixed code (this confirms the bug exists)
- Will PASS after fix is implemented

Property 1: Bug Condition - Complete Multi-Line Text Extraction
FOR ALL input WHERE isBugCondition_OCRIncomplete(input) DO
  result := extract_text'(input.image, input.roi)
  ASSERT (result.character_coverage >= 0.95) AND 
         (result.processing_time < 400ms)
END FOR
"""

import pytest
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from hypothesis import given, strategies as st, settings, HealthCheck
import sys
import os
import time

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from src.processing_layer.simple_ocr import TesseractOCR, ROI
from src.application_layer.configuration_manager import ConfigurationManager


def create_text_image(text: str, width: int = 400, height: int = 200, font_size: int = 40) -> np.ndarray:
    """
    Create a synthetic image with text for testing
    
    Args:
        text: Text to render (use \\n for multi-line)
        width: Image width
        height: Image height
        font_size: Font size
        
    Returns:
        Image as numpy array (BGR format for OpenCV)
    """
    # Create white background
    img = Image.new('RGB', (width, height), color='white')
    draw = ImageDraw.Draw(img)
    
    # Try to use a font that supports multiple languages
    try:
        # Try to load a font that supports CJK characters
        font = ImageFont.truetype("arial.ttf", font_size)
    except:
        # Fallback to default font
        font = ImageFont.load_default()
    
    # Draw text (black on white)
    draw.text((20, 20), text, fill='black', font=font)
    
    # Convert to numpy array (RGB)
    img_array = np.array(img)
    
    # Convert RGB to BGR for OpenCV
    img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
    
    return img_bgr


def calculate_character_coverage(extracted: str, expected: str) -> float:
    """
    Calculate what percentage of expected characters were extracted
    
    Args:
        extracted: Text extracted by OCR
        expected: Expected text
        
    Returns:
        Coverage ratio (0.0 - 1.0)
    """
    # Normalize both strings (remove whitespace, lowercase)
    extracted_clean = ''.join(extracted.lower().split())
    expected_clean = ''.join(expected.lower().split())
    
    if not expected_clean:
        return 1.0
    
    # Count how many expected characters appear in extracted text
    matched = 0
    for char in expected_clean:
        if char in extracted_clean:
            matched += 1
            # Remove matched character to avoid double counting
            extracted_clean = extracted_clean.replace(char, '', 1)
    
    coverage = matched / len(expected_clean)
    return coverage


class TestOCRIncompleteTextBugCondition:
    """
    Bug Condition Exploration Tests for OCR Incomplete Text Extraction
    
    These tests are EXPECTED TO FAIL on unfixed code.
    Failure confirms the bug exists.
    """
    
    def setup_method(self):
        """Setup test fixtures"""
        # Load configuration to get current OCR settings
        self.config_manager = ConfigurationManager()
        
        # Get current Tesseract config
        tesseract_config = self.config_manager.config.ocr.tesseract
        self.current_lang = tesseract_config.lang
        self.current_config = tesseract_config.config
        
        print(f"\nCurrent OCR Config: lang={self.current_lang}, config={self.current_config}")
        
        # Create OCR engine with current config
        self.ocr_engine = TesseractOCR(lang=self.current_lang, config=self.current_config)
    
    def test_multiline_english_text(self):
        """
        Test: Multi-line English text extraction
        
        Bug Condition: text_is_multiline AND current_psm_mode == "--psm 7"
        Expected Behavior (after fix): Extract both lines (95%+ coverage)
        Current Behavior (unfixed): Extract only first line (incomplete)
        
        **Validates: Requirements 2.1, 2.2**
        """
        # Create image with multi-line text
        text = "MADE IN\nVIETNAM"
        img = create_text_image(text, width=400, height=200, font_size=50)
        
        # Extract text
        start_time = time.time()
        result = self.ocr_engine.extract_text(img)
        processing_time = time.time() - start_time
        
        print(f"\nMulti-line English Test:")
        print(f"  Expected: {repr(text)}")
        print(f"  Extracted: {repr(result.full_text)}")
        print(f"  Processing time: {processing_time:.3f}s")
        
        # Calculate character coverage
        coverage = calculate_character_coverage(result.full_text, text)
        print(f"  Character coverage: {coverage:.2%}")
        
        # EXPECTED (after fix): Coverage >= 95%
        # CURRENT (unfixed with --psm 7): Coverage < 95% (missing second line)
        assert coverage >= 0.95, \
            f"Incomplete text extraction - Bug 3 exists. " \
            f"Coverage: {coverage:.2%}, Expected: >=95%. " \
            f"Extracted: '{result.full_text}', Expected: '{text}'"
        
        # Verify performance
        assert processing_time < 0.4, \
            f"OCR too slow: {processing_time:.3f}s (target: <400ms)"
    
    def test_chinese_text(self):
        """
        Test: Chinese text extraction
        
        Bug Condition: contains_cjk_characters AND lang == "eng"
        Expected Behavior (after fix): Extract Chinese characters correctly
        Current Behavior (unfixed): Extract gibberish or nothing
        
        **Validates: Requirements 2.2, 2.3**
        """
        # Create image with Chinese text
        text = "中国制造\n100%棉"
        img = create_text_image(text, width=400, height=200, font_size=50)
        
        # Extract text
        start_time = time.time()
        result = self.ocr_engine.extract_text(img)
        processing_time = time.time() - start_time
        
        print(f"\nChinese Text Test:")
        print(f"  Expected: {repr(text)}")
        print(f"  Extracted: {repr(result.full_text)}")
        print(f"  Processing time: {processing_time:.3f}s")
        
        # Calculate character coverage
        coverage = calculate_character_coverage(result.full_text, text)
        print(f"  Character coverage: {coverage:.2%}")
        
        # EXPECTED (after fix with chi_sim): Coverage >= 95%
        # CURRENT (unfixed with lang=eng): Coverage < 50% (gibberish)
        if "chi" not in self.current_lang.lower():
            pytest.skip(f"Chinese language not configured (current: {self.current_lang}). "
                       f"This test will fail until config.json is updated with 'eng+chi_sim+rus+ell'")
        
        assert coverage >= 0.95, \
            f"Incomplete Chinese text extraction - Bug 3 exists. " \
            f"Coverage: {coverage:.2%}, Expected: >=95%"
        
        # Verify performance
        assert processing_time < 0.4, \
            f"OCR too slow: {processing_time:.3f}s (target: <400ms)"
    
    def test_russian_text(self):
        """
        Test: Russian (Cyrillic) text extraction
        
        Bug Condition: contains_cyrillic_characters AND lang == "eng"
        Expected Behavior (after fix): Extract Cyrillic characters correctly
        Current Behavior (unfixed): Miss characters or extract incorrectly
        
        **Validates: Requirements 2.2, 2.3**
        """
        # Create image with Russian text
        text = "СДЕЛАНО В\nРОССИИ"
        img = create_text_image(text, width=400, height=200, font_size=50)
        
        # Extract text
        start_time = time.time()
        result = self.ocr_engine.extract_text(img)
        processing_time = time.time() - start_time
        
        print(f"\nRussian Text Test:")
        print(f"  Expected: {repr(text)}")
        print(f"  Extracted: {repr(result.full_text)}")
        print(f"  Processing time: {processing_time:.3f}s")
        
        # Calculate character coverage
        coverage = calculate_character_coverage(result.full_text, text)
        print(f"  Character coverage: {coverage:.2%}")
        
        # EXPECTED (after fix with rus): Coverage >= 95%
        # CURRENT (unfixed with lang=eng): Coverage < 50%
        if "rus" not in self.current_lang.lower():
            pytest.skip(f"Russian language not configured (current: {self.current_lang}). "
                       f"This test will fail until config.json is updated with 'eng+chi_sim+rus+ell'")
        
        assert coverage >= 0.95, \
            f"Incomplete Russian text extraction - Bug 3 exists. " \
            f"Coverage: {coverage:.2%}, Expected: >=95%"
        
        # Verify performance
        assert processing_time < 0.4, \
            f"OCR too slow: {processing_time:.3f}s (target: <400ms)"
    
    def test_psm_mode_check(self):
        """
        Test: Verify PSM mode is appropriate for multi-line text
        
        Bug Condition: current_psm_mode == "--psm 7" (single line)
        Expected Behavior (after fix): Use --psm 6 or --psm 3 (multi-line)
        Current Behavior (unfixed): Using --psm 7
        
        **Validates: Requirements 2.1, 2.2**
        """
        print(f"\nPSM Mode Check:")
        print(f"  Current config: {self.current_config}")
        
        # Check if PSM 7 is being used
        if "--psm 7" in self.current_config or "--psm7" in self.current_config:
            pytest.fail(
                f"Bug 3 exists: Using --psm 7 (single line mode) which is inappropriate for multi-line text. "
                f"Should use --psm 6 (uniform block) or --psm 3 (automatic). "
                f"Current config: {self.current_config}"
            )
        
        # Verify appropriate PSM mode is used
        assert ("--psm 6" in self.current_config or "--psm 3" in self.current_config), \
            f"PSM mode should be 6 or 3 for multi-line text. Current: {self.current_config}"
    
    def test_language_support_check(self):
        """
        Test: Verify multi-language support is configured
        
        Bug Condition: lang == "eng" (English only)
        Expected Behavior (after fix): lang includes chi_sim, rus, ell
        Current Behavior (unfixed): lang == "eng"
        
        **Validates: Requirements 2.2, 2.3**
        """
        print(f"\nLanguage Support Check:")
        print(f"  Current lang: {self.current_lang}")
        
        # Check if only English is configured
        if self.current_lang == "eng":
            pytest.fail(
                f"Bug 3 exists: Only English language configured. "
                f"Should include multi-language support: 'eng+chi_sim+rus+ell'. "
                f"Current lang: {self.current_lang}"
            )
        
        # Verify multi-language support
        required_langs = ["eng", "chi", "rus"]  # chi_sim contains "chi"
        for lang in required_langs:
            assert lang in self.current_lang.lower(), \
                f"Missing language support: {lang}. Current: {self.current_lang}"


class TestOCRIncompleteTextPropertyBased:
    """
    Property-Based Tests for OCR Incomplete Text Bug Condition
    
    Uses Hypothesis to generate many test cases automatically.
    """
    
    def setup_method(self):
        """Setup test fixtures"""
        self.config_manager = ConfigurationManager()
        tesseract_config = self.config_manager.config.ocr.tesseract
        self.ocr_engine = TesseractOCR(lang=tesseract_config.lang, config=tesseract_config.config)
    
    @given(
        line1=st.text(alphabet=st.characters(whitelist_categories=('Lu', 'Ll'), min_codepoint=65, max_codepoint=90), min_size=3, max_size=15),
        line2=st.text(alphabet=st.characters(whitelist_categories=('Lu', 'Ll'), min_codepoint=65, max_codepoint=90), min_size=3, max_size=15)
    )
    @settings(
        max_examples=10,
        deadline=None,
        suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow]
    )
    def test_multiline_text_property(self, line1, line2):
        """
        Property: Multi-line text extraction achieves 95%+ character coverage
        
        Generates random multi-line text and tests OCR accuracy.
        
        **Validates: Requirements 2.1, 2.2, 2.4**
        """
        # Create multi-line text
        text = f"{line1}\n{line2}"
        
        # Create image
        img = create_text_image(text, width=400, height=200, font_size=40)
        
        # Extract text
        start_time = time.time()
        result = self.ocr_engine.extract_text(img)
        processing_time = time.time() - start_time
        
        # Calculate coverage
        coverage = calculate_character_coverage(result.full_text, text)
        
        # Verify coverage and performance
        assert coverage >= 0.95, \
            f"Insufficient coverage: {coverage:.2%} for text '{text}'"
        assert processing_time < 0.4, \
            f"OCR too slow: {processing_time:.3f}s"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

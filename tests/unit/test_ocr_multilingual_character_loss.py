"""
Bug Condition Exploration Test for OCR Multilingual Character Loss

This test reproduces the OCR Multilingual Character Loss Bug:
- Chinese and Russian characters are lost or misrecognized in final output
- EXPECTED TO FAIL on unfixed code (this confirms the bug exists)
- Will PASS after fix is implemented

Property 1: Bug Condition - Chinese and Russian Character Extraction
FOR ALL input WHERE isBugCondition_MultilingualLoss(input) DO
  result := process_roi'(input.image)
  ASSERT (result.full_text CONTAINS all_expected_chinese_characters) AND
         (result.full_text CONTAINS all_expected_russian_characters) AND
         (result.full_text CONTAINS characters_with_confidence >= 0.4) AND
         (result.full_text CONTAINS isolated_cjk_characters)
END FOR

**Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8**
"""

import pytest
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
import sys
import os
import time

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from src.processing_layer.data_manager import DataManager
from src.processing_layer.ocr_engines import HybridOCR
from src.processing_layer.image_processor import preprocess_for_ocr


def create_multilingual_label(text: str, width: int = 400, height: int = 150, font_size: int = 48) -> np.ndarray:
    """
    Create a synthetic label image with multilingual text
    
    Args:
        text: Text to render (supports Chinese, Russian, English)
        width: Image width
        height: Image height
        font_size: Font size
        
    Returns:
        Image as numpy array (BGR format for OpenCV)
    """
    # Create white background
    img = Image.new('RGB', (width, height), color='white')
    draw = ImageDraw.Draw(img)
    
    # Try to use fonts that support CJK and Cyrillic
    font = None
    font_paths = [
        "C:/Windows/Fonts/msyh.ttc",      # Microsoft YaHei (Chinese)
        "C:/Windows/Fonts/simsun.ttc",    # SimSun (Chinese)
        "C:/Windows/Fonts/arial.ttf",     # Arial (supports Cyrillic)
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",  # Linux
        "/System/Library/Fonts/PingFang.ttc",  # macOS
    ]
    
    for font_path in font_paths:
        try:
            font = ImageFont.truetype(font_path, font_size)
            break
        except:
            continue
    
    if font is None:
        # Fallback to default font
        font = ImageFont.load_default()
        print(f"Warning: Using default font, may not support all characters")
    
    # Draw text (black on white)
    draw.text((20, 40), text, fill='black', font=font)
    
    # Convert to numpy array (RGB)
    img_array = np.array(img)
    
    # Convert RGB to BGR for OpenCV
    img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
    
    return img_bgr


class TestOCRMultilingualCharacterLossBugCondition:
    """
    Bug Condition Exploration Tests for OCR Multilingual Character Loss
    
    These tests are EXPECTED TO FAIL on unfixed code.
    Failure confirms the bug exists and surfaces counterexamples.
    
    Root Causes Being Tested:
    1. Insufficient upscaling (2x not enough for complex Chinese characters)
    2. EasyOCR language conflict (Chinese + Russian incompatible)
    3. Overly strict confidence threshold (0.8 filters out valid characters)
    4. Aggressive text cleaning (removes isolated CJK/Cyrillic characters)
    """
    
    def setup_method(self):
        """Setup test fixtures"""
        # Create DataManager with current (unfixed) configuration
        # This uses upscale 2x, confidence threshold 0.8, Chinese+Russian together
        self.data_manager = DataManager(lang='eng+rus+chi_sim', use_gpu=False)
        
        print(f"\n{'='*60}")
        print(f"Testing UNFIXED code:")
        print(f"  - Upscale: 2x (insufficient for complex Chinese)")
        print(f"  - Confidence threshold: {self.data_manager.confidence_threshold}")
        print(f"  - Languages: eng+rus+chi_sim (conflict expected)")
        print(f"{'='*60}")
    
    def test_chinese_complex_characters_missing(self):
        """
        Test Case 1: Complex Chinese characters are lost due to insufficient upscaling
        
        Bug Condition: text contains "运动鞋" (complex characters with 11+ strokes)
        Expected Behavior (after fix): All characters extracted ("运动鞋")
        Current Behavior (unfixed): Missing "动" character due to 2x upscale
        
        Root Cause: preprocess_for_ocr() uses 2x upscale, not enough for complex strokes
        
        **Validates: Requirements 1.1, 1.2**
        """
        # Create label with complex Chinese text
        text = "运动鞋"  # "Sports shoes" - "动" has 11 strokes
        img = create_multilingual_label(text, width=300, height=100, font_size=48)
        
        print(f"\n{'='*60}")
        print(f"Test 1: Chinese Complex Characters")
        print(f"{'='*60}")
        print(f"Expected text: '{text}'")
        print(f"Expected characters: 运 (yùn), 动 (dòng), 鞋 (xié)")
        
        # Process with current (unfixed) pipeline
        start_time = time.time()
        result = self.data_manager.process_roi(img)
        processing_time = time.time() - start_time
        
        print(f"\nResults:")
        print(f"  Extracted text: '{result.full_text}'")
        print(f"  Confidence: {result.confidence*100:.1f}%")
        print(f"  Status: {result.status}")
        print(f"  Processing time: {processing_time:.3f}s")
        print(f"  Number of regions: {len(result.regions)}")
        
        # Check each character
        for char in text:
            if char in result.full_text:
                print(f"  ✓ Character '{char}' found")
            else:
                print(f"  ✗ Character '{char}' MISSING (Bug confirmed!)")
        
        # EXPECTED (after fix with 3x upscale): All characters present
        # CURRENT (unfixed with 2x upscale): Missing "动" character
        assert text in result.full_text or all(char in result.full_text for char in text), \
            f"Chinese character loss detected - Bug exists! " \
            f"Expected: '{text}', Got: '{result.full_text}'. " \
            f"Missing characters indicate insufficient upscaling (2x → need 3x)"
    
    def test_russian_cyrillic_misrecognition(self):
        """
        Test Case 2: Russian Cyrillic characters misrecognized as Latin
        
        Bug Condition: text contains "РАЗМЕР" (Russian Cyrillic)
        Expected Behavior (after fix): Correct Cyrillic extraction ("РАЗМЕР")
        Current Behavior (unfixed): Recognized as Latin "PA3MEP" or similar
        
        Root Cause: EasyOCR loads Chinese + Russian together, causing model conflict
        
        **Validates: Requirements 1.3, 1.4**
        """
        # Create label with Russian Cyrillic text
        text = "РАЗМЕР"  # "SIZE" in Russian
        img = create_multilingual_label(text, width=300, height=100, font_size=48)
        
        print(f"\n{'='*60}")
        print(f"Test 2: Russian Cyrillic Characters")
        print(f"{'='*60}")
        print(f"Expected text: '{text}'")
        print(f"Expected characters: Р, А, З, М, Е, Р (Cyrillic)")
        
        # Process with current (unfixed) pipeline
        start_time = time.time()
        result = self.data_manager.process_roi(img)
        processing_time = time.time() - start_time
        
        print(f"\nResults:")
        print(f"  Extracted text: '{result.full_text}'")
        print(f"  Confidence: {result.confidence*100:.1f}%")
        print(f"  Status: {result.status}")
        print(f"  Processing time: {processing_time:.3f}s")
        
        # Check for Cyrillic vs Latin confusion
        # Common misrecognitions: Р→P, А→A, З→3, Е→E
        if result.full_text:
            has_cyrillic = any('\u0400' <= char <= '\u04ff' for char in result.full_text)
            has_latin = any('A' <= char <= 'Z' or 'a' <= char <= 'z' for char in result.full_text)
            has_digits = any(char.isdigit() for char in result.full_text)
            
            print(f"  Contains Cyrillic: {has_cyrillic}")
            print(f"  Contains Latin: {has_latin}")
            print(f"  Contains Digits: {has_digits}")
            
            if has_latin or has_digits:
                print(f"  ✗ Cyrillic→Latin/Digit substitution detected (Bug confirmed!)")
        
        # EXPECTED (after fix with Chinese+English only): Correct Cyrillic
        # CURRENT (unfixed with Chinese+Russian conflict): Latin substitution
        assert text in result.full_text or all(char in result.full_text for char in text), \
            f"Russian character misrecognition detected - Bug exists! " \
            f"Expected: '{text}', Got: '{result.full_text}'. " \
            f"Latin/digit substitution indicates EasyOCR language conflict (Chinese+Russian incompatible)"
    
    def test_low_confidence_characters_filtered(self):
        """
        Test Case 3: Characters with confidence 0.4-0.8 are filtered out
        
        Bug Condition: text has confidence between 0.4 and 0.8
        Expected Behavior (after fix): Characters kept (threshold 0.4)
        Current Behavior (unfixed): Characters filtered (threshold 0.8)
        
        Root Cause: DataManager.confidence_threshold = 0.8 is too strict
        
        **Validates: Requirements 1.6**
        """
        # Create label with Chinese text that typically has medium confidence
        text = "尺码"  # "Size" in Chinese - often has confidence 0.5-0.7
        img = create_multilingual_label(text, width=200, height=100, font_size=40)
        
        print(f"\n{'='*60}")
        print(f"Test 3: Low Confidence Characters")
        print(f"{'='*60}")
        print(f"Expected text: '{text}'")
        print(f"Current confidence threshold: {self.data_manager.confidence_threshold}")
        
        # Process with current (unfixed) pipeline
        start_time = time.time()
        result = self.data_manager.process_roi(img)
        processing_time = time.time() - start_time
        
        print(f"\nResults:")
        print(f"  Extracted text: '{result.full_text}'")
        print(f"  Confidence: {result.confidence*100:.1f}%")
        print(f"  Status: {result.status}")
        print(f"  Needs retry: {result.needs_retry}")
        
        # Check if characters were filtered due to low confidence
        if result.confidence < 0.8 and (not result.full_text or result.status == "CHƯA CHẮC CHẮN"):
            print(f"  ✗ Characters filtered due to confidence < 0.8 (Bug confirmed!)")
        
        # EXPECTED (after fix with threshold 0.4): Text extracted even with confidence 0.4-0.8
        # CURRENT (unfixed with threshold 0.8): Text filtered or marked uncertain
        assert result.full_text and result.confidence >= 0.4, \
            f"Low confidence character filtering detected - Bug exists! " \
            f"Expected: '{text}' with confidence >= 0.4, Got: '{result.full_text}' with {result.confidence:.2f}. " \
            f"Status '{result.status}' indicates overly strict threshold (0.8 → need 0.4)"
    
    def test_isolated_cjk_character_removed(self):
        """
        Test Case 4: Isolated CJK characters are removed by clean_text()
        
        Bug Condition: text contains isolated CJK character "码"
        Expected Behavior (after fix): Character preserved
        Current Behavior (unfixed): Character removed by "isolated single character" logic
        
        Root Cause: clean_text() may not properly detect CJK characters
        
        **Validates: Requirements 1.7**
        """
        # Create label with isolated CJK character
        text = "码"  # "Code/Size" - single character
        img = create_multilingual_label(text, width=150, height=100, font_size=48)
        
        print(f"\n{'='*60}")
        print(f"Test 4: Isolated CJK Character")
        print(f"{'='*60}")
        print(f"Expected text: '{text}'")
        print(f"Character type: CJK (should be preserved)")
        
        # Process with current (unfixed) pipeline
        start_time = time.time()
        result = self.data_manager.process_roi(img)
        processing_time = time.time() - start_time
        
        print(f"\nResults:")
        print(f"  Extracted text: '{result.full_text}'")
        print(f"  Text length: {len(result.full_text)}")
        print(f"  Confidence: {result.confidence*100:.1f}%")
        
        # Check if isolated character was removed
        if not result.full_text or text not in result.full_text:
            print(f"  ✗ Isolated CJK character removed (Bug confirmed!)")
        else:
            print(f"  ✓ Isolated CJK character preserved")
        
        # EXPECTED (after fix): Isolated CJK character preserved
        # CURRENT (unfixed): May be removed by clean_text() logic
        assert text in result.full_text, \
            f"Isolated CJK character removal detected - Bug exists! " \
            f"Expected: '{text}', Got: '{result.full_text}'. " \
            f"Empty result indicates clean_text() removed valid CJK character"
    
    def test_integration_multilingual_label(self):
        """
        Test Case 5: Integration test with mixed Chinese + Russian + English
        
        Bug Condition: Label contains all three languages
        Expected Behavior (after fix): All characters extracted correctly
        Current Behavior (unfixed): Multiple bugs manifest together
        
        This test demonstrates the combined effect of all root causes.
        
        **Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8**
        """
        # Create realistic multilingual label
        text = "运动鞋 SIZE РАЗМЕР"  # Chinese + English + Russian
        img = create_multilingual_label(text, width=500, height=100, font_size=40)
        
        print(f"\n{'='*60}")
        print(f"Test 5: Integration - Multilingual Label")
        print(f"{'='*60}")
        print(f"Expected text: '{text}'")
        print(f"Languages: Chinese (运动鞋) + English (SIZE) + Russian (РАЗМЕР)")
        
        # Process with current (unfixed) pipeline
        start_time = time.time()
        result = self.data_manager.process_roi(img)
        processing_time = time.time() - start_time
        
        print(f"\nResults:")
        print(f"  Extracted text: '{result.full_text}'")
        print(f"  Confidence: {result.confidence*100:.1f}%")
        print(f"  Status: {result.status}")
        print(f"  Processing time: {processing_time:.3f}s")
        print(f"  Number of regions: {len(result.regions)}")
        
        # Analyze what was extracted
        chinese_chars = "运动鞋"
        english_word = "SIZE"
        russian_chars = "РАЗМЕР"
        
        chinese_found = all(char in result.full_text for char in chinese_chars)
        english_found = english_word in result.full_text
        russian_found = all(char in result.full_text for char in russian_chars)
        
        print(f"\nCharacter Analysis:")
        print(f"  Chinese '运动鞋': {'✓ Found' if chinese_found else '✗ Missing'}")
        print(f"  English 'SIZE': {'✓ Found' if english_found else '✗ Missing'}")
        print(f"  Russian 'РАЗМЕР': {'✓ Found' if russian_found else '✗ Missing'}")
        
        # EXPECTED (after fix): All languages extracted correctly
        # CURRENT (unfixed): Multiple issues (missing Chinese, Russian→Latin, etc.)
        assert chinese_found and english_found and russian_found, \
            f"Multilingual character loss detected - Bug exists! " \
            f"Expected: '{text}', Got: '{result.full_text}'. " \
            f"Missing/incorrect characters indicate multiple root causes: " \
            f"insufficient upscaling, language conflict, strict threshold"
    
    def test_current_configuration_check(self):
        """
        Test Case 6: Verify current configuration matches bug conditions
        
        This test documents the current (unfixed) configuration that causes the bug.
        
        **Validates: Requirements 1.1, 1.3, 1.6**
        """
        print(f"\n{'='*60}")
        print(f"Test 6: Configuration Check")
        print(f"{'='*60}")
        
        # Check confidence threshold
        print(f"\nConfidence Threshold:")
        print(f"  Current: {self.data_manager.confidence_threshold}")
        print(f"  Expected (after fix): 0.4")
        
        if self.data_manager.confidence_threshold > 0.4:
            print(f"  ✗ Threshold too high (Bug condition confirmed)")
        
        # Check OCR engine language configuration
        print(f"\nOCR Engine Configuration:")
        if hasattr(self.data_manager.ocr, '_easy_langs'):
            print(f"  EasyOCR languages: {self.data_manager.ocr._easy_langs}")
            
            # Check for Chinese + Russian conflict
            has_chinese = any(lang in ['ch_sim', 'ch_tra'] for lang in self.data_manager.ocr._easy_langs)
            has_russian = 'ru' in self.data_manager.ocr._easy_langs
            
            if has_chinese and has_russian:
                print(f"  ✗ Chinese + Russian conflict detected (Bug condition confirmed)")
                print(f"  Expected (after fix): Chinese + English only")
        
        # Check preprocessing configuration
        print(f"\nPreprocessing Configuration:")
        print(f"  Current: preprocess_for_ocr() with 2x upscale")
        print(f"  Expected (after fix): preprocess_for_ocr_aggressive() with 3x upscale for Chinese")
        
        print(f"\n{'='*60}")
        print(f"Configuration check complete - Bug conditions documented")
        print(f"{'='*60}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])

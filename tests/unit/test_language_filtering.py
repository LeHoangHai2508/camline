"""
Unit tests for language filtering helper methods in HybridOCR

Tests the _filter_cjk_and_english and _filter_cyrillic methods
to ensure they correctly filter text by language character sets.
"""

import pytest
import sys
import os

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from processing_layer.ocr_engines import HybridOCR


class TestLanguageFiltering:
    """Test language filtering helper methods"""
    
    @pytest.fixture
    def hybrid_ocr(self):
        """Create HybridOCR instance for testing"""
        # Create with minimal config (we only need the filtering methods)
        return HybridOCR(lang='chi_tra+rus')
    
    def test_filter_cjk_and_english_chinese_only(self, hybrid_ocr):
        """Test filtering Chinese-only text"""
        input_text = "越南製造"
        result = hybrid_ocr._filter_cjk_and_english(input_text)
        assert result == "越南製造"
    
    def test_filter_cjk_and_english_mixed_chinese_english(self, hybrid_ocr):
        """Test filtering mixed Chinese and English text"""
        input_text = "越南製造 SIZE"
        result = hybrid_ocr._filter_cjk_and_english(input_text)
        assert result == "越南製造 SIZE"
    
    def test_filter_cjk_and_english_removes_cyrillic(self, hybrid_ocr):
        """Test that Cyrillic is removed from CJK+English filter"""
        input_text = "越南 SIZE РАЗМЕР"
        result = hybrid_ocr._filter_cjk_and_english(input_text)
        assert result == "越南 SIZE"
        assert "РАЗМЕР" not in result
    
    def test_filter_cjk_and_english_keeps_digits(self, hybrid_ocr):
        """Test that digits are preserved"""
        input_text = "越南製造 123 SIZE"
        result = hybrid_ocr._filter_cjk_and_english(input_text)
        assert result == "越南製造 123 SIZE"
    
    def test_filter_cjk_and_english_keeps_punctuation(self, hybrid_ocr):
        """Test that common punctuation is preserved"""
        input_text = "越南製造, SIZE: 42."
        result = hybrid_ocr._filter_cjk_and_english(input_text)
        assert result == "越南製造, SIZE: 42."
    
    def test_filter_cjk_and_english_empty_string(self, hybrid_ocr):
        """Test filtering empty string"""
        result = hybrid_ocr._filter_cjk_and_english("")
        assert result == ""
    
    def test_filter_cjk_and_english_only_cyrillic(self, hybrid_ocr):
        """Test filtering text with only Cyrillic (should return empty)"""
        input_text = "РАЗМЕР"
        result = hybrid_ocr._filter_cjk_and_english(input_text)
        assert result == ""
    
    def test_filter_cyrillic_cyrillic_only(self, hybrid_ocr):
        """Test filtering Cyrillic-only text"""
        input_text = "РАЗМЕР"
        result = hybrid_ocr._filter_cyrillic(input_text)
        assert result == "РАЗМЕР"
    
    def test_filter_cyrillic_removes_chinese(self, hybrid_ocr):
        """Test that Chinese is removed from Cyrillic filter"""
        input_text = "越南 РАЗМЕР"
        result = hybrid_ocr._filter_cyrillic(input_text)
        assert result == "РАЗМЕР"
        assert "越南" not in result
    
    def test_filter_cyrillic_removes_english(self, hybrid_ocr):
        """Test that English is removed from Cyrillic filter"""
        input_text = "SIZE РАЗМЕР"
        result = hybrid_ocr._filter_cyrillic(input_text)
        assert result == "РАЗМЕР"
        assert "SIZE" not in result
    
    def test_filter_cyrillic_keeps_digits(self, hybrid_ocr):
        """Test that digits are preserved in Cyrillic filter"""
        input_text = "РАЗМЕР 42"
        result = hybrid_ocr._filter_cyrillic(input_text)
        assert result == "РАЗМЕР 42"
    
    def test_filter_cyrillic_keeps_spaces(self, hybrid_ocr):
        """Test that spaces are preserved in Cyrillic filter"""
        input_text = "РАЗМЕР ЦВЕТ"
        result = hybrid_ocr._filter_cyrillic(input_text)
        assert result == "РАЗМЕР ЦВЕТ"
    
    def test_filter_cyrillic_empty_string(self, hybrid_ocr):
        """Test filtering empty string"""
        result = hybrid_ocr._filter_cyrillic("")
        assert result == ""
    
    def test_filter_cyrillic_only_chinese_english(self, hybrid_ocr):
        """Test filtering text with only Chinese/English (should return empty)"""
        input_text = "越南製造 SIZE"
        result = hybrid_ocr._filter_cyrillic(input_text)
        assert result == ""
    
    def test_filter_cjk_and_english_strips_whitespace(self, hybrid_ocr):
        """Test that leading/trailing whitespace is stripped"""
        input_text = "  越南製造 SIZE  "
        result = hybrid_ocr._filter_cjk_and_english(input_text)
        assert result == "越南製造 SIZE"
    
    def test_filter_cyrillic_strips_whitespace(self, hybrid_ocr):
        """Test that leading/trailing whitespace is stripped"""
        input_text = "  РАЗМЕР  "
        result = hybrid_ocr._filter_cyrillic(input_text)
        assert result == "РАЗМЕР"
    
    def test_double_pass_merge_scenario(self, hybrid_ocr):
        """Test realistic double-pass merge scenario"""
        # Pass 1 result (EasyOCR): Chinese + English + some Russian
        pass1_text = "越南製造 SIZE РАЗМЕР"
        pass1_filtered = hybrid_ocr._filter_cjk_and_english(pass1_text)
        
        # Pass 2 result (Tesseract): Russian + some Chinese/English
        pass2_text = "越南製造 SIZE РАЗМЕР"
        pass2_filtered = hybrid_ocr._filter_cyrillic(pass2_text)
        
        # Merge
        merged = f"{pass1_filtered} {pass2_filtered}".strip()
        
        # Should have Chinese + English from Pass 1, Russian from Pass 2
        assert "越南製造" in merged
        assert "SIZE" in merged
        assert "РАЗМЕР" in merged
        # Should not have duplicates
        assert merged.count("越南製造") == 1
        assert merged.count("SIZE") == 1
        assert merged.count("РАЗМЕР") == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

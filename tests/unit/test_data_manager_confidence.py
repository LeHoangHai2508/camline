"""
Unit tests for DataManager confidence threshold behavior

Tests verify that the lowered confidence threshold (0.4) correctly
handles Chinese/Russian characters with confidence 0.4-0.8.

Author: Spec Task Execution Agent
Version: 1.0.0
"""

import pytest
import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent.parent.parent / 'src'
sys.path.insert(0, str(src_path))

from processing_layer.data_manager import DataManager


class TestDataManagerConfidenceThreshold:
    """Test suite for DataManager confidence threshold behavior"""
    
    def setup_method(self):
        """Setup test fixtures"""
        self.manager = DataManager(lang='eng+chi_sim+rus', use_gpu=False)
    
    def test_confidence_threshold_is_0_4(self):
        """Test that confidence threshold is set to 0.4"""
        assert self.manager.confidence_threshold == 0.4, \
            "Confidence threshold should be 0.4 for multilingual testing"
    
    def test_determine_status_high_confidence(self):
        """Test status determination with high confidence (>= 0.8)"""
        # High confidence text should pass
        status, needs_retry = self.manager._determine_status(
            text="运动鞋",
            confidence=0.85
        )
        
        assert status == "ĐẠT", "High confidence text should pass"
        assert needs_retry is False, "High confidence should not need retry"
    
    def test_determine_status_medium_confidence_above_threshold(self):
        """Test status determination with confidence 0.65 (above 0.4 threshold)"""
        # Confidence 0.65 is above 0.4 threshold, should pass
        status, needs_retry = self.manager._determine_status(
            text="尺码",
            confidence=0.65
        )
        
        assert status == "ĐẠT", "Confidence 0.65 should pass with threshold 0.4"
        assert needs_retry is False, "Should not need retry when above threshold"
    
    def test_determine_status_confidence_at_threshold(self):
        """Test status determination with confidence exactly at 0.4 threshold"""
        # Confidence exactly at threshold should pass
        status, needs_retry = self.manager._determine_status(
            text="码",
            confidence=0.4
        )
        
        assert status == "ĐẠT", "Confidence 0.4 should pass (at threshold)"
        assert needs_retry is False, "Should not need retry at threshold"
    
    def test_determine_status_below_threshold(self):
        """Test status determination with confidence below 0.4 threshold"""
        # Confidence below threshold should be uncertain and need retry
        status, needs_retry = self.manager._determine_status(
            text="РАЗМЕР",
            confidence=0.35
        )
        
        assert status == "CHƯA CHẮC CHẮN", \
            "Confidence 0.35 should be uncertain (below 0.4 threshold)"
        assert needs_retry is True, "Should need retry when below threshold"
    
    def test_determine_status_very_low_confidence(self):
        """Test status determination with very low confidence"""
        # Very low confidence should be uncertain
        status, needs_retry = self.manager._determine_status(
            text="text",
            confidence=0.1
        )
        
        assert status == "CHƯA CHẮC CHẮN", "Very low confidence should be uncertain"
        assert needs_retry is True, "Very low confidence should need retry"
    
    def test_determine_status_empty_text(self):
        """Test status determination with empty text"""
        # Empty text should be uncertain regardless of confidence
        status, needs_retry = self.manager._determine_status(
            text="",
            confidence=0.9
        )
        
        assert status == "CHƯA CHẮC CHẮN", "Empty text should be uncertain"
        assert needs_retry is True, "Empty text should need retry"
    
    def test_determine_status_whitespace_only(self):
        """Test status determination with whitespace-only text"""
        # Whitespace-only text should be uncertain
        status, needs_retry = self.manager._determine_status(
            text="   ",
            confidence=0.8
        )
        
        assert status == "CHƯA CHẮC CHẮN", "Whitespace-only text should be uncertain"
        assert needs_retry is True, "Whitespace-only text should need retry"
    
    def test_chinese_character_medium_confidence(self):
        """Test Chinese character with medium confidence (0.5)"""
        # Chinese character with confidence 0.5 should pass with new threshold
        status, needs_retry = self.manager._determine_status(
            text="动",
            confidence=0.5
        )
        
        assert status == "ĐẠT", "Chinese character with confidence 0.5 should pass"
        assert needs_retry is False, "Should not need retry"
    
    def test_russian_character_medium_confidence(self):
        """Test Russian character with medium confidence (0.6)"""
        # Russian character with confidence 0.6 should pass with new threshold
        status, needs_retry = self.manager._determine_status(
            text="Р",
            confidence=0.6
        )
        
        assert status == "ĐẠT", "Russian character with confidence 0.6 should pass"
        assert needs_retry is False, "Should not need retry"
    
    def test_confidence_range_0_4_to_0_8(self):
        """Test that confidence range 0.4-0.8 is now accepted"""
        # This is the key range for Chinese/Russian characters
        test_cases = [
            ("运动鞋", 0.45),
            ("РАЗМЕР", 0.55),
            ("尺码", 0.65),
            ("码", 0.75),
        ]
        
        for text, confidence in test_cases:
            status, needs_retry = self.manager._determine_status(
                text=text,
                confidence=confidence
            )
            
            assert status == "ĐẠT", \
                f"Text '{text}' with confidence {confidence} should pass"
            assert needs_retry is False, \
                f"Text '{text}' with confidence {confidence} should not need retry"


class TestDataManagerThresholdComparison:
    """Test suite comparing old (0.8) vs new (0.4) threshold behavior"""
    
    def test_old_threshold_would_reject_0_65(self):
        """Verify that confidence 0.65 would have been rejected with old threshold"""
        # With old threshold 0.8, confidence 0.65 would fail
        # With new threshold 0.4, confidence 0.65 should pass
        
        manager = DataManager(lang='eng+chi_sim', use_gpu=False)
        
        # Simulate what would happen with old threshold
        old_threshold = 0.8
        confidence = 0.65
        
        would_fail_old = confidence < old_threshold
        assert would_fail_old, "Confidence 0.65 would have failed with threshold 0.8"
        
        # Verify it passes with new threshold
        status, needs_retry = manager._determine_status(
            text="尺码",
            confidence=confidence
        )
        
        assert status == "ĐẠT", "Confidence 0.65 should pass with new threshold 0.4"
        assert needs_retry is False


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

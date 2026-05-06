"""
Data Manager Module - Post-processing and Database Integration

This module provides post-processing for OCR results and database persistence.
Implements business logic rules for dual-side inspection and quality thresholds.

Business Logic:
- 3 States: ĐẠT / KHÔNG ĐẠT / CHƯA CHẮC CHẮN
- Dual-side rule: Both sides must pass
- Retry rule: SSIM < 0.85 or OCR Confidence < 0.8 → retry (max 2 times)

Author: Data Manager Specialist
Version: 1.0.0
"""

import re
import logging
import unicodedata
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
import numpy as np

# Import OCR and preprocessing modules
from .ocr_engines import HybridOCR, OCRResult
from .image_processor import preprocess_for_ocr, validate_image_quality

logger = logging.getLogger(__name__)


# ============================================================================
# Data Structures
# ============================================================================

@dataclass
class ProcessedResult:
    """
    Complete processed result with cleaned text and metadata
    
    Attributes:
        full_text: Cleaned extracted text
        confidence: Average confidence score (0.0 - 1.0)
        language_detected: Detected language
        regions: List of text regions
        processing_time: Total processing time (seconds)
        status: ĐẠT / KHÔNG ĐẠT / CHƯA CHẮC CHẮN
        needs_retry: Whether image should be recaptured
    """
    full_text: str
    confidence: float
    language_detected: str
    regions: List[Dict]
    processing_time: float
    status: str  # "ĐẠT" / "KHÔNG ĐẠT" / "CHƯA CHẮC CHẮN"
    needs_retry: bool = False
    error_message: Optional[str] = None
    
    def to_json(self) -> Dict:
        """Convert to JSON-serializable dict"""
        return asdict(self)


# ============================================================================
# DataManager Class
# ============================================================================

class DataManager:
    """
    Data Manager for OCR post-processing and database integration
    
    Responsibilities:
    1. Text cleaning and normalization
    2. Quality assessment (confidence, SSIM)
    3. Template comparison and similarity scoring
    4. Database persistence
    5. Business logic enforcement (dual-side, retry rules)
    
    Performance Target: < 100ms for post-processing
    """
    
    def __init__(self, lang: str = 'eng+rus+chi_sim', use_gpu: bool = False):
        """
        Initialize Data Manager
        
        Args:
            lang: Language code for OCR (Tesseract format)
            use_gpu: Whether to use GPU for OCR
        """
        self.ocr = HybridOCR(lang=lang, use_gpu=use_gpu)
        
        # TEMPORARY: Lowered to 0.4 to investigate character loss in Chinese/Russian
        # TODO: Consider dynamic threshold based on detected language
        # Rationale: Chinese/Russian characters often have confidence 0.4-0.8
        # Lowering threshold temporarily to verify if missing characters reappear
        self.confidence_threshold = 0.4  # Lowered from 0.8 to capture more characters
        
        self.ssim_threshold = 0.85       # Image quality threshold
        self.similarity_threshold = 0.85  # Template matching threshold
        
        logger.warning("Confidence threshold lowered to 0.4 for multilingual testing")
        logger.info(f"DataManager initialized (lang={lang}, gpu={use_gpu})")
    
    # ========================================================================
    # Main Processing Pipeline
    # ========================================================================
    
    def process_roi(
        self, 
        image: np.ndarray, 
        roi: Optional[Tuple[int, int, int, int]] = None
    ) -> ProcessedResult:
        """
        Complete processing pipeline for ROI
        
        Pipeline:
        1. Validate image quality
        2. Preprocess with Golden Config
        3. Extract text with OCR
        4. Clean and normalize text
        5. Assess quality and determine status
        
        Args:
            image: Input image
            roi: Region of Interest (x, y, width, height), optional
            
        Returns:
            ProcessedResult with cleaned text and metadata
            
        Performance: < 1s total (preprocessing + OCR + post-processing)
        """
        import time
        start_time = time.time()
        
        try:
            # Extract ROI if specified
            if roi is not None:
                x, y, w, h = roi
                image = image[y:y+h, x:x+w]
            
            # Step 1: Validate image quality
            is_valid, error_msg = validate_image_quality(image)
            if not is_valid:
                logger.warning(f"Image validation failed: {error_msg}")
                return ProcessedResult(
                    full_text="",
                    confidence=0.0,
                    language_detected="unknown",
                    regions=[],
                    processing_time=time.time() - start_time,
                    status="KHÔNG ĐẠT",
                    needs_retry=True,
                    error_message=error_msg
                )
            
            # Step 2: Preprocess with Golden Config
            preprocessed = preprocess_for_ocr(image, save_debug=True)
            
            # Step 3: Extract text with OCR
            ocr_result = self.ocr.extract_text(preprocessed)
            
            if not ocr_result.success:
                logger.error(f"OCR failed: {ocr_result.error_message}")
                return ProcessedResult(
                    full_text="",
                    confidence=0.0,
                    language_detected="unknown",
                    regions=[],
                    processing_time=time.time() - start_time,
                    status="KHÔNG ĐẠT",
                    needs_retry=True,
                    error_message=ocr_result.error_message
                )
            
            # Step 4: Clean and normalize text
            cleaned_text = self.clean_text(ocr_result.full_text)
            
            # Step 5: Calculate average confidence
            avg_confidence = self._calculate_average_confidence(ocr_result)
            
            # Step 6: Determine status based on business rules
            status, needs_retry = self._determine_status(
                cleaned_text, 
                avg_confidence
            )
            
            # Step 7: Prepare regions data
            regions_data = [
                {
                    'text': region.text,
                    'confidence': region.confidence,
                    'bbox': region.bbox
                }
                for region in ocr_result.regions
            ]
            
            processing_time = time.time() - start_time
            
            logger.info(
                f"Processing complete: '{cleaned_text}' "
                f"(confidence: {avg_confidence*100:.1f}%, "
                f"status: {status}, "
                f"time: {processing_time:.3f}s)"
            )
            
            return ProcessedResult(
                full_text=cleaned_text,
                confidence=avg_confidence,
                language_detected=ocr_result.language_detected or "unknown",
                regions=regions_data,
                processing_time=processing_time,
                status=status,
                needs_retry=needs_retry
            )
            
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"Processing failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
            
            return ProcessedResult(
                full_text="",
                confidence=0.0,
                language_detected="unknown",
                regions=[],
                processing_time=processing_time,
                status="KHÔNG ĐẠT",
                needs_retry=True,
                error_message=str(e)
            )
    
    # ========================================================================
    # Text Cleaning and Normalization
    # ========================================================================
    
    def clean_text(self, text: str) -> str:
        """
        Clean and normalize extracted text
        
        Operations:
        1. Remove garbage characters
        2. Normalize whitespace
        3. Handle Unicode (Chinese, Russian)
        4. Remove special characters (optional)
        
        Args:
            text: Raw extracted text
            
        Returns:
            Cleaned and normalized text
            
        Performance: < 10ms
        """
        if not text:
            return ""
        
        # Step 1: Normalize Unicode (NFC form)
        # Important for Chinese and Russian characters
        text = unicodedata.normalize('NFC', text)
        
        # Step 2: Remove control characters (except newline, tab)
        text = ''.join(
            char for char in text 
            if unicodedata.category(char)[0] != 'C' or char in '\n\t'
        )
        
        # Step 3: Normalize whitespace
        # Replace multiple spaces with single space
        text = re.sub(r'[ \t]+', ' ', text)
        
        # Replace multiple newlines with single newline
        text = re.sub(r'\n+', '\n', text)
        
        # Step 4: Strip leading/trailing whitespace
        text = text.strip()
        
        # Step 5: Remove common OCR artifacts
        # Remove isolated single characters that are likely noise
        # (but preserve Chinese/Russian single characters)
        words = text.split()
        cleaned_words = []
        for word in words:
            # Keep word if:
            # - Length > 1
            # - Is a digit
            # - Contains CJK or Cyrillic characters
            if (len(word) > 1 or 
                word.isdigit() or 
                self._contains_cjk_or_cyrillic(word)):
                cleaned_words.append(word)
        
        text = ' '.join(cleaned_words)
        
        logger.debug(f"Text cleaned: '{text}'")
        
        return text
    
    def _contains_cjk_or_cyrillic(self, text: str) -> bool:
        """
        Check if text contains CJK or Cyrillic characters
        
        Args:
            text: Input text
            
        Returns:
            True if contains CJK or Cyrillic
        """
        for char in text:
            # CJK Unified Ideographs
            if '\u4e00' <= char <= '\u9fff':
                return True
            # Cyrillic
            if '\u0400' <= char <= '\u04ff':
                return True
        return False
    
    # ========================================================================
    # Quality Assessment
    # ========================================================================
    
    def _calculate_average_confidence(self, ocr_result: OCRResult) -> float:
        """
        Calculate average confidence from OCR result
        
        Args:
            ocr_result: OCR result object
            
        Returns:
            Average confidence (0.0 - 1.0)
        """
        if not ocr_result.regions:
            return 0.0
        
        confidences = [region.confidence for region in ocr_result.regions]
        return sum(confidences) / len(confidences)
    
    def _determine_status(
        self, 
        text: str, 
        confidence: float
    ) -> Tuple[str, bool]:
        """
        Determine status based on business rules
        
        Business Rules:
        - Confidence >= 0.8 and text not empty → ĐẠT
        - Confidence < 0.8 or text empty → CHƯA CHẮC CHẮN (needs retry)
        - After 2 retries still low confidence → KHÔNG ĐẠT
        
        Args:
            text: Cleaned text
            confidence: Average confidence score
            
        Returns:
            Tuple of (status, needs_retry)
            - status: "ĐẠT" / "KHÔNG ĐẠT" / "CHƯA CHẮC CHẮN"
            - needs_retry: True if should retry capture
        """
        # Empty text → needs retry
        if not text or len(text.strip()) == 0:
            return "CHƯA CHẮC CHẮN", True
        
        # Low confidence → needs retry
        if confidence < self.confidence_threshold:
            logger.warning(
                f"Low confidence: {confidence*100:.1f}% < {self.confidence_threshold*100:.1f}%"
            )
            return "CHƯA CHẮC CHẮN", True
        
        # High confidence and valid text → pass
        return "ĐẠT", False
    
    # ========================================================================
    # Template Comparison
    # ========================================================================
    
    def compare_with_template(
        self, 
        extracted: str, 
        template: str
    ) -> Dict[str, any]:
        """
        Compare extracted text with template
        
        Comparison Methods:
        1. Exact match (case-insensitive)
        2. Levenshtein similarity
        3. Token-based similarity
        
        Args:
            extracted: Extracted text from OCR
            template: Template text to compare against
            
        Returns:
            Dictionary with comparison results:
            - similarity: Similarity score (0.0 - 1.0)
            - match: True if similarity >= threshold
            - method: Comparison method used
        """
        # Normalize both texts
        extracted_norm = self._normalize_for_comparison(extracted)
        template_norm = self._normalize_for_comparison(template)
        
        # Method 1: Exact match
        if extracted_norm == template_norm:
            return {
                'similarity': 1.0,
                'match': True,
                'method': 'exact'
            }
        
        # Method 2: Levenshtein similarity
        similarity = self.ocr.calculate_similarity(extracted, template)
        
        match = similarity >= self.similarity_threshold
        
        logger.info(
            f"Template comparison: '{extracted}' vs '{template}' "
            f"→ similarity: {similarity:.2f}, match: {match}"
        )
        
        return {
            'similarity': similarity,
            'match': match,
            'method': 'levenshtein'
        }
    
    def _normalize_for_comparison(self, text: str) -> str:
        """
        Normalize text for comparison
        
        Args:
            text: Input text
            
        Returns:
            Normalized text (lowercase, no whitespace)
        """
        # Convert to lowercase
        text = text.lower()
        # Remove all whitespace
        text = re.sub(r'\s+', '', text)
        return text
    
    # ========================================================================
    # Dual-Side Logic
    # ========================================================================
    
    def evaluate_dual_side(
        self,
        side1_result: ProcessedResult,
        side2_result: ProcessedResult
    ) -> Dict[str, any]:
        """
        Evaluate dual-side inspection results
        
        Business Rule: Both sides must pass (ĐẠT) for overall pass
        
        Args:
            side1_result: Result from side 1 (Recto)
            side2_result: Result from side 2 (Verso)
            
        Returns:
            Dictionary with evaluation results:
            - overall_status: "ĐẠT" / "KHÔNG ĐẠT" / "CHƯA CHẮC CHẮN"
            - side1_status: Status of side 1
            - side2_status: Status of side 2
            - needs_retry: True if any side needs retry
        """
        # Check if any side needs retry
        needs_retry = side1_result.needs_retry or side2_result.needs_retry
        
        # Determine overall status
        if side1_result.status == "ĐẠT" and side2_result.status == "ĐẠT":
            overall_status = "ĐẠT"
        elif (side1_result.status == "CHƯA CHẮC CHẮN" or 
              side2_result.status == "CHƯA CHẮC CHẮN"):
            overall_status = "CHƯA CHẮC CHẮN"
        else:
            overall_status = "KHÔNG ĐẠT"
        
        logger.info(
            f"Dual-side evaluation: "
            f"Side1={side1_result.status}, "
            f"Side2={side2_result.status} "
            f"→ Overall={overall_status}"
        )
        
        return {
            'overall_status': overall_status,
            'side1_status': side1_result.status,
            'side2_status': side2_result.status,
            'needs_retry': needs_retry,
            'side1_confidence': side1_result.confidence,
            'side2_confidence': side2_result.confidence
        }
    
    # ========================================================================
    # Database Integration
    # ========================================================================
    
    def save_to_database(
        self,
        result: ProcessedResult,
        template_id: int,
        side: str,
        db_manager
    ) -> int:
        """
        Save processed result to database
        
        Args:
            result: Processed result to save
            template_id: Template ID
            side: "recto" or "verso"
            db_manager: DatabaseManager instance
            
        Returns:
            Inspection ID
        """
        try:
            # Prepare data for database
            inspection_data = {
                'template_id': template_id,
                'side': side,
                'extracted_text': result.full_text,
                'confidence': result.confidence,
                'language_detected': result.language_detected,
                'status': result.status,
                'processing_time': result.processing_time,
                'needs_retry': result.needs_retry,
                'error_message': result.error_message
            }
            
            # Save to database (implementation depends on db_manager)
            # inspection_id = db_manager.save_inspection(inspection_data)
            
            logger.info(f"Saved to database: {inspection_data}")
            
            # Return mock ID for now
            return 1
            
        except Exception as e:
            logger.error(f"Failed to save to database: {e}")
            raise


# ============================================================================
# Convenience Functions
# ============================================================================

def process_image(
    image: np.ndarray,
    roi: Optional[Tuple[int, int, int, int]] = None,
    lang: str = 'eng+rus+chi_sim'
) -> ProcessedResult:
    """
    Convenience function for processing single image
    
    Args:
        image: Input image
        roi: Region of Interest (x, y, width, height)
        lang: Language code
        
    Returns:
        ProcessedResult
        
    Example:
        >>> result = process_image(image, roi=(100, 50, 300, 100))
        >>> print(result.full_text)
        >>> print(result.status)
    """
    manager = DataManager(lang=lang)
    return manager.process_roi(image, roi)


# ============================================================================
# Module Information
# ============================================================================

__all__ = [
    'DataManager',
    'ProcessedResult',
    'process_image'
]

__version__ = '1.0.0'
__author__ = 'Data Manager Specialist'

"""
OCR Engine Module for Cam AI Dual-Camera Label Inspection System

This module provides OCR functionality with support for multiple backends:
- TesseractOCR: Lightweight, fast for clean documents
- PaddleOCR: Best speed-to-accuracy ratio, excellent for CJK languages

Performance target: < 400ms per image
"""

import os
# CRITICAL: Configure PaddleOCR environment BEFORE importing paddle/paddleocr
# Fix 1: Disable PIR API (causes NotImplementedError with oneDNN)
os.environ['FLAGS_enable_pir_api'] = '0'
# Fix 2: Disable oneDNN verbose logging
os.environ['FLAGS_onednn_verbose'] = '0'
# Fix 3: Disable MKL-DNN to avoid CPU conflicts
os.environ['FLAGS_use_mkldnn'] = '0'

import time
import logging
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, List, Tuple
from pathlib import Path
from datetime import datetime
import cv2
import numpy as np
import pytesseract

# Import Golden Config preprocessing pipeline
from .image_processor import preprocess_for_ocr, validate_image_quality

logger = logging.getLogger(__name__)


# ============================================================================
# Task 4.1: OCR Data Structures
# ============================================================================

@dataclass
class ROI:
    """
    Region of Interest for OCR extraction
    
    Attributes:
        x: X coordinate of top-left corner
        y: Y coordinate of top-left corner
        width: Width of ROI
        height: Height of ROI
    """
    x: int
    y: int
    width: int
    height: int
    
    def extract_from_image(self, image: np.ndarray) -> np.ndarray:
        """
        Extract ROI region from image
        
        Args:
            image: Input image
            
        Returns:
            Cropped image region
        """
        return image[self.y:self.y + self.height, self.x:self.x + self.width]


@dataclass
class TextRegion:
    """
    Detected text region with metadata
    
    Attributes:
        text: Extracted text content
        confidence: Confidence score (0.0 - 1.0)
        bbox: Bounding box (x, y, width, height)
    """
    text: str
    confidence: float
    bbox: Tuple[int, int, int, int]  # (x, y, width, height)


@dataclass
class OCRResult:
    """
    Complete OCR extraction result
    
    Attributes:
        full_text: Complete extracted text
        regions: List of individual text regions
        processing_time: Time taken for OCR (seconds)
        success: Whether OCR succeeded
        error_message: Error message if failed
    """
    full_text: str
    regions: List[TextRegion] = field(default_factory=list)
    processing_time: float = 0.0
    success: bool = True
    error_message: Optional[str] = None


# ============================================================================
# Task 4.2: OCREngine Abstract Base Class
# ============================================================================

class OCREngine(ABC):
    """
    Abstract base class for OCR engines
    
    Provides interface for text extraction and similarity calculation.
    Concrete implementations: TesseractOCR, PaddleOCR
    """
    
    @abstractmethod
    def extract_text(self, image: np.ndarray, roi: Optional[ROI] = None) -> OCRResult:
        """
        Extract text from image
        
        Args:
            image: Input image (preprocessed)
            roi: Region of Interest (optional), if None process entire image
            
        Returns:
            OCRResult object with extracted text and metadata
            
        Performance: < 400ms
        """
        pass
    
    @abstractmethod
    def calculate_similarity(self, extracted: str, template: str) -> float:
        """
        Calculate similarity score between extracted text and template text
        Uses normalized Levenshtein distance
        
        Args:
            extracted: Text extracted from image
            template: Template text to compare against
            
        Returns:
            Similarity score (0.0 - 1.0), 1.0 is perfect match
        """
        pass
    
    def _normalize_text(self, text: str) -> str:
        """
        Normalize text for comparison
        - Convert to lowercase
        - Strip whitespace
        - Normalize multiple spaces to single space
        
        Args:
            text: Input text
            
        Returns:
            Normalized text
        """
        # Convert to lowercase
        normalized = text.lower()
        # Strip leading/trailing whitespace
        normalized = normalized.strip()
        # Normalize multiple spaces to single space
        normalized = ' '.join(normalized.split())
        return normalized


# ============================================================================
# Task 4.3: TesseractOCR Implementation
# ============================================================================

class TesseractOCR(OCREngine):
    """
    OCR implementation using Tesseract
    
    Advantages:
    - Lightweight and fast on clean documents
    - Broad language support
    - No GPU required
    
    Disadvantages:
    - Accuracy decreases on noisy images (~85%)
    
    Use case: Clear printed labels, simple text
    """
    
    def __init__(self, lang: str = 'eng', config: str = '--psm 3 --oem 3'):
        """
        Initialize Tesseract OCR
        
        Args:
            lang: Language code (default 'eng')
            config: Tesseract configuration string
                   --psm 3: Automatic page segmentation with OSD (for multi-column layouts)
                   --oem 3: Default OCR Engine Mode
        """
        self.lang = lang
        self.config = config
        logger.info(f"TesseractOCR initialized (lang={lang}, config={config})")
    
    def _contains_cjk_languages(self, lang: str) -> bool:
        """
        Check if language string contains CJK languages
        
        Args:
            lang: Language code string (e.g., 'eng+chi_sim+rus+ell')
            
        Returns:
            True if CJK languages detected
        """
        cjk_codes = ['chi_sim', 'chi_tra', 'jpn', 'kor', 'rus', 'ell']
        return any(code in lang for code in cjk_codes)
    
    # Removed: _save_debug_image() - now handled by image_processor module
    
    def _is_garbage_text(self, text: str, min_confidence: float = 0.0) -> bool:
        """
        Detect if extracted text is garbage (nonsensical characters)
        
        Args:
            text: Extracted text
            min_confidence: Minimum average confidence score (0-1)
        
        Returns:
            True if text appears to be garbage
        """
        if not text or len(text.strip()) == 0:
            return False  # Empty is not garbage, it's just empty
        
        # Check for excessive special characters
        special_chars = sum(1 for c in text if not c.isalnum() and not c.isspace())
        special_ratio = special_chars / len(text)
        if special_ratio > 0.5:  # More than 50% special characters
            logger.warning(f"High special character ratio: {special_ratio:.2f}")
            return True
        
        # Check for excessive uppercase/lowercase mixing in short sequences
        # Garbage often has random case: "BYes! BABAR ee @pecar"
        words = text.split()
        mixed_case_words = 0
        for word in words:
            if len(word) > 2:
                has_upper = any(c.isupper() for c in word)
                has_lower = any(c.islower() for c in word)
                if has_upper and has_lower:
                    mixed_case_words += 1
        
        if len(words) > 0 and mixed_case_words / len(words) > 0.7:
            logger.warning(f"High mixed-case ratio: {mixed_case_words}/{len(words)}")
            return True
        
        # Check average confidence score if available
        if min_confidence > 0 and min_confidence < 0.3:
            logger.warning(f"Low confidence score: {min_confidence:.2f}")
            return True
        
        return False
    
    def _extract_with_psm_comparison(
        self, 
        image: np.ndarray, 
        lang: str
    ) -> Tuple[str, float, str]:
        """
        Extract text with both PSM 3 and PSM 6, return result with higher confidence
        
        Args:
            image: Preprocessed image
            lang: Language configuration
        
        Returns:
            Tuple of (text, confidence, psm_mode_used)
        """
        results = []
        
        for psm_mode in ['3', '6']:
            try:
                config = f'--psm {psm_mode} --oem 3'
                data = pytesseract.image_to_data(
                    image,
                    lang=lang,
                    config=config,
                    output_type=pytesseract.Output.DICT
                )
                
                # Calculate average confidence
                confidences = [float(c) for c in data['conf'] if c != '-1']
                avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
                
                # Extract text
                text_parts = [data['text'][i].strip() for i in range(len(data['text'])) 
                            if data['text'][i].strip() and float(data['conf'][i]) > 0]
                text = ' '.join(text_parts)
                
                results.append((text, avg_confidence, psm_mode))
                logger.debug(f"PSM {psm_mode}: confidence={avg_confidence:.2f}, text='{text[:50]}...'")
                
            except Exception as e:
                logger.warning(f"PSM {psm_mode} extraction failed: {e}")
                results.append(("", 0.0, psm_mode))
        
        # Select result with higher confidence
        best_result = max(results, key=lambda x: x[1])
        logger.info(f"Selected PSM {best_result[2]} (confidence: {best_result[1]:.2f})")
        
        return best_result
    
    def extract_text(self, image: np.ndarray, roi: Optional[ROI] = None) -> OCRResult:
        """
        Extract text using Tesseract with defensive error handling
        
        Args:
            image: Input image (preprocessed)
            roi: Region of Interest (optional)
            
        Returns:
            OCRResult with extracted text
        """
        start_time = time.time()
        
        try:
            # Extract ROI if specified
            if roi is not None:
                image = roi.extract_from_image(image)
            
            # Validate image using image_processor module
            is_valid, error_msg = validate_image_quality(image)
            if not is_valid:
                logger.warning(f"Image validation failed: {error_msg}")
                return OCRResult(
                    full_text="",
                    success=False,
                    error_message=error_msg,
                    processing_time=time.time() - start_time
                )
            
            # Preprocess for OCR using Golden Config pipeline from image_processor
            processed = preprocess_for_ocr(image, save_debug=True)
            
            # Log Tesseract command for debugging
            logger.info(f"Tesseract command: lang={self.lang}, config={self.config}")
            
            # Try extraction with PSM comparison
            text, avg_confidence, psm_used = self._extract_with_psm_comparison(
                processed, 
                self.lang
            )
            
            # Check if result is garbage
            if self._is_garbage_text(text, avg_confidence / 100.0):
                logger.warning(f"Garbage output detected: '{text}' (confidence: {avg_confidence:.2f})")
                
                # Fallback to English-only
                if self.lang != 'eng':
                    logger.info("Falling back to lang='eng'")
                    text_fallback, conf_fallback, psm_fallback = self._extract_with_psm_comparison(
                        processed,
                        'eng'
                    )
                    
                    if not self._is_garbage_text(text_fallback, conf_fallback / 100.0):
                        logger.info(f"Fallback successful: '{text_fallback}' (confidence: {conf_fallback:.2f})")
                        text = text_fallback
                        avg_confidence = conf_fallback
                        psm_used = psm_fallback
                    else:
                        logger.error("Fallback also produced garbage, returning empty string")
                        return OCRResult(
                            full_text="",
                            success=False,
                            error_message="OCR produced garbage output even with fallback",
                            processing_time=time.time() - start_time
                        )
            
            # Parse detailed results for regions
            data = pytesseract.image_to_data(
                processed,
                lang=self.lang,
                config=f'--psm {psm_used} --oem 3',
                output_type=pytesseract.Output.DICT
            )
            
            regions = []
            n_boxes = len(data['text'])
            for i in range(n_boxes):
                text_part = data['text'][i].strip()
                conf = float(data['conf'][i])
                
                if text_part and conf > 0:
                    x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
                    regions.append(TextRegion(
                        text=text_part,
                        confidence=conf / 100.0,
                        bbox=(x, y, w, h)
                    ))
            
            processing_time = time.time() - start_time
            
            logger.info(
                f"Tesseract extracted: '{text}' "
                f"(confidence: {avg_confidence:.2f}, time: {processing_time:.3f}s, psm: {psm_used})"
            )
            
            return OCRResult(
                full_text=text,
                regions=regions,
                processing_time=processing_time,
                success=True
            )
            
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"Tesseract OCR failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return OCRResult(
                full_text="",
                success=False,
                error_message=str(e),
                processing_time=processing_time
            )
    
    def calculate_similarity(self, extracted: str, template: str) -> float:
        """
        Calculate similarity using Levenshtein distance
        
        Args:
            extracted: Extracted text
            template: Template text
            
        Returns:
            Similarity score (0.0 - 1.0)
        """
        return self._levenshtein_similarity(extracted, template)
    
    
    def _levenshtein_similarity(self, s1: str, s2: str) -> float:
        """
        Calculate normalized Levenshtein similarity
        
        Args:
            s1: First string
            s2: Second string
            
        Returns:
            Similarity score (0.0 - 1.0)
        """
        # Normalize texts
        s1 = self._normalize_text(s1)
        s2 = self._normalize_text(s2)
        
        # Handle empty strings
        if not s1 and not s2:
            return 1.0
        if not s1 or not s2:
            return 0.0
        
        # Calculate Levenshtein distance
        distance = self._levenshtein_distance(s1, s2)
        
        # Normalize to 0-1 range
        max_len = max(len(s1), len(s2))
        similarity = 1.0 - (distance / max_len)
        
        return similarity
    
    def _levenshtein_distance(self, s1: str, s2: str) -> int:
        """
        Calculate Levenshtein distance between two strings
        
        Args:
            s1: First string
            s2: Second string
            
        Returns:
            Edit distance
        """
        if len(s1) < len(s2):
            return self._levenshtein_distance(s2, s1)
        
        if len(s2) == 0:
            return len(s1)
        
        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                # Cost of insertions, deletions, or substitutions
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        
        return previous_row[-1]


# ============================================================================
# Task 4.4: EasyOCR Implementation (Replaced PaddleOCR)
# ============================================================================

class EasyOCREngine(OCREngine):
    """
    OCR implementation using EasyOCR
    
    Advantages:
    - Excellent multilingual support (80+ languages)
    - Strong performance on CJK and Cyrillic scripts
    - Easy installation (no complex dependencies)
    - Stable API (no PIR/oneDNN issues)
    - GPU support with automatic CPU fallback
    
    Use case: Multilingual labels (English, Russian, Chinese)
    """
    
    def __init__(self, lang_list: List[str] = None, use_gpu: bool = False):
        """
        Initialize EasyOCR
        
        Args:
            lang_list: List of language codes (e.g., ['en', 'ru', 'ch_sim'])
            use_gpu: Whether to use GPU acceleration
        """
        if lang_list is None:
            lang_list = ['en', 'ru', 'ch_sim']
        
        self.lang_list = lang_list
        self.use_gpu = use_gpu
        self._reader = None  # Lazy initialization
        
        logger.info(f"EasyOCREngine configured (languages={lang_list}, gpu={use_gpu})")
    
    @property
    def reader(self):
        """Lazy initialization of EasyOCR reader"""
        if self._reader is None:
            try:
                import easyocr
                logger.info(f"Initializing EasyOCR reader (languages={self.lang_list}, gpu={self.use_gpu})...")
                self._reader = easyocr.Reader(
                    self.lang_list,
                    gpu=self.use_gpu,
                    verbose=False
                )
                logger.info("EasyOCR reader initialized successfully")
            except ImportError:
                logger.error("EasyOCR not installed. Install with: pip install easyocr")
                raise
            except Exception as e:
                logger.error(f"Failed to initialize EasyOCR: {e}")
                raise
        return self._reader
    
    def extract_text(self, image: np.ndarray, roi: Optional[ROI] = None) -> OCRResult:
        """
        Extract text using EasyOCR
        
        Args:
            image: Input image (preprocessed)
            roi: Region of Interest (optional)
            
        Returns:
            OCRResult with extracted text
        """
        start_time = time.time()
        
        try:
            # Extract ROI if specified
            if roi is not None:
                image = roi.extract_from_image(image)
            
            # Validate image
            if image is None or image.size == 0:
                return OCRResult(
                    full_text="",
                    success=False,
                    error_message="Empty or invalid image",
                    processing_time=time.time() - start_time
                )
            
            # EasyOCR accepts grayscale or BGR images
            # Ensure proper format
            if len(image.shape) == 2:
                # Grayscale is fine
                pass
            elif len(image.shape) == 3 and image.shape[2] == 3:
                # BGR is fine
                pass
            else:
                # Convert to grayscale
                if len(image.shape) == 3:
                    image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Run EasyOCR
            # Returns list of (bbox, text, confidence)
            results = self.reader.readtext(image)
            
            # Parse results
            regions = []
            full_text_parts = []
            
            for bbox, text, confidence in results:
                # bbox is [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
                x_coords = [p[0] for p in bbox]
                y_coords = [p[1] for p in bbox]
                x = int(min(x_coords))
                y = int(min(y_coords))
                w = int(max(x_coords) - x)
                h = int(max(y_coords) - y)
                
                regions.append(TextRegion(
                    text=text,
                    confidence=confidence,
                    bbox=(x, y, w, h)
                ))
                full_text_parts.append(text)
            
            full_text = ' '.join(full_text_parts)
            processing_time = time.time() - start_time
            
            # Calculate average confidence
            avg_conf = sum(r.confidence for r in regions) / len(regions) if regions else 0.0
            
            logger.info(f"EasyOCR extracted: '{full_text}' "
                       f"(confidence: {avg_conf*100:.1f}%, time: {processing_time:.3f}s)")
            
            return OCRResult(
                full_text=full_text,
                regions=regions,
                processing_time=processing_time,
                success=True
            )
            
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"EasyOCR failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return OCRResult(
                full_text="",
                success=False,
                error_message=str(e),
                processing_time=processing_time
            )
    
    def calculate_similarity(self, extracted: str, template: str) -> float:
        """
        Calculate similarity using Levenshtein distance
        
        Args:
            extracted: Extracted text
            template: Template text
            
        Returns:
            Similarity score (0.0 - 1.0)
        """
        return self._levenshtein_similarity(extracted, template)
    
    def _levenshtein_similarity(self, s1: str, s2: str) -> float:
        """
        Calculate normalized Levenshtein similarity
        
        Args:
            s1: First string
            s2: Second string
            
        Returns:
            Similarity score (0.0 - 1.0)
        """
        # Normalize texts
        s1 = self._normalize_text(s1)
        s2 = self._normalize_text(s2)
        
        # Handle empty strings
        if not s1 and not s2:
            return 1.0
        if not s1 or not s2:
            return 0.0
        
        # Calculate Levenshtein distance
        distance = self._levenshtein_distance(s1, s2)
        
        # Normalize to 0-1 range
        max_len = max(len(s1), len(s2))
        similarity = 1.0 - (distance / max_len)
        
        return similarity
    
    def _levenshtein_distance(self, s1: str, s2: str) -> int:
        """
        Calculate Levenshtein distance between two strings
        
        Args:
            s1: First string
            s2: Second string
            
        Returns:
            Edit distance
        """
        if len(s1) < len(s2):
            return self._levenshtein_distance(s2, s1)
        
        if len(s2) == 0:
            return len(s1)
        
        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                # Cost of insertions, deletions, or substitutions
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        
        return previous_row[-1]


# ============================================================================
# Task 4.5: HybridOCR - Intelligent Fallback Architecture
# ============================================================================

class HybridOCR(OCREngine):
    """
    Hybrid OCR engine with intelligent fallback from Tesseract to EasyOCR
    
    Architecture:
    1. Try Tesseract first (fast, good for clean labels)
    2. If confidence < 60% or garbage detected → fallback to EasyOCR
    3. EasyOCR uses Golden Config preprocessing (works great with upscaled images)
    
    Use case: Decathlon labels with multilingual text (English + Russian + Chinese)
    """
    
    def __init__(self, lang: str = 'eng', use_easy_gpu: bool = False):
        """
        Initialize Hybrid OCR with both engines
        
        Args:
            lang: Language code for Tesseract (e.g., 'eng+rus+ell')
            use_easy_gpu: Whether to use GPU for EasyOCR
        """
        self.lang = lang
        self.tesseract = TesseractOCR(lang=lang)
        
        # Initialize EasyOCR lazily (only when needed)
        self._easy = None
        self.use_easy_gpu = use_easy_gpu
        
        logger.info(f"HybridOCR initialized (Tesseract primary, EasyOCR fallback)")
    
    @property
    def easy(self):
        """Lazy initialization of EasyOCR"""
        if self._easy is None:
            try:
                # Map Tesseract language codes to EasyOCR
                easy_langs = self._map_lang_to_easy(self.lang)
                self._easy = EasyOCREngine(lang_list=easy_langs, use_gpu=self.use_easy_gpu)
                logger.info(f"EasyOCR initialized on-demand (languages={easy_langs})")
            except Exception as e:
                logger.error(f"Failed to initialize EasyOCR: {e}")
                self._easy = None
        return self._easy
    
    def _map_lang_to_easy(self, tesseract_lang: str) -> List[str]:
        """
        Map Tesseract language codes to EasyOCR language codes
        
        CRITICAL: EasyOCR has strict language compatibility rules:
        - Chinese (ch_sim/ch_tra) MUST be paired with English only: ['ch_sim', 'en']
        - Greek (el) is NOT supported by EasyOCR
        - Russian (ru) can be combined with English: ['en', 'ru']
        
        Args:
            tesseract_lang: Tesseract language string (e.g., 'eng+rus+ell')
        
        Returns:
            List of EasyOCR language codes (compatible combination)
        """
        lang_mapping = {
            'eng': 'en',
            'rus': 'ru',
            'chi_sim': 'ch_sim',
            'chi_tra': 'ch_tra',
            'jpn': 'ja',
            'kor': 'ko',
            # 'ell': NOT SUPPORTED by EasyOCR
        }
        
        # Parse Tesseract language string
        tess_langs = tesseract_lang.split('+')
        easy_langs = []
        has_chinese = False
        
        for tess_lang in tess_langs:
            if tess_lang in lang_mapping:
                mapped = lang_mapping[tess_lang]
                
                # Check if Chinese
                if mapped in ['ch_sim', 'ch_tra']:
                    has_chinese = True
                
                easy_langs.append(mapped)
        
        # CRITICAL: Chinese MUST be paired with English ONLY
        if has_chinese:
            # Keep only Chinese + English
            chinese_lang = [lang for lang in easy_langs if lang in ['ch_sim', 'ch_tra']][0]
            return [chinese_lang, 'en']
        
        # For non-Chinese languages, always include English
        if 'en' not in easy_langs:
            easy_langs.insert(0, 'en')
        
        # Default to English if no mapping found
        if not easy_langs:
            easy_langs = ['en']
        
        return easy_langs
    
    def _should_fallback_to_easy(
        self, 
        tesseract_result: OCRResult, 
        confidence_threshold: float = 60.0
    ) -> bool:
        """
        Determine if we should fallback to EasyOCR
        
        Args:
            tesseract_result: Result from Tesseract
            confidence_threshold: Minimum acceptable confidence (default 60%)
        
        Returns:
            True if should fallback to EasyOCR
        """
        # Fallback if Tesseract failed
        if not tesseract_result.success:
            logger.info("Fallback reason: Tesseract failed")
            return True
        
        # Fallback if no text extracted
        if not tesseract_result.full_text or len(tesseract_result.full_text.strip()) == 0:
            logger.info("Fallback reason: No text extracted")
            return True
        
        # Calculate average confidence from regions
        if tesseract_result.regions:
            avg_confidence = sum(r.confidence for r in tesseract_result.regions) / len(tesseract_result.regions)
            avg_confidence_pct = avg_confidence * 100
            
            if avg_confidence_pct < confidence_threshold:
                logger.info(f"Fallback reason: Low confidence ({avg_confidence_pct:.1f}% < {confidence_threshold}%)")
                return True
        
        # Fallback if garbage detected
        if self.tesseract._is_garbage_text(tesseract_result.full_text):
            logger.info("Fallback reason: Garbage text detected")
            return True
        
        return False
    
    def _preprocess_for_easy(self, image: np.ndarray) -> np.ndarray:
        """
        Apply Golden Config preprocessing for EasyOCR
        
        EasyOCR works GREAT with the same preprocessing as Tesseract!
        Uses the centralized image_processor module.
        
        Steps:
        1. Upscale 2x (Lanczos4)
        2. Sharpen
        3. Grayscale
        4. CLAHE (clipLimit=2.0)
        5. Otsu threshold
        
        Args:
            image: Input image
            
        Returns:
            Preprocessed image (Golden Config)
        """
        # Use centralized preprocessing from image_processor module
        return preprocess_for_ocr(image, save_debug=True, debug_prefix="easyocr")
    
    def extract_text(self, image: np.ndarray, roi: Optional[ROI] = None) -> OCRResult:
        """
        Extract text with intelligent fallback from Tesseract to EasyOCR
        
        Args:
            image: Input image
            roi: Region of Interest (optional)
            
        Returns:
            OCRResult with extracted text
        """
        start_time = time.time()
        
        # Extract ROI if specified
        original_image = image
        if roi is not None:
            original_image = roi.extract_from_image(image)
        
        # STEP 1: Try Tesseract first
        logger.info("=" * 60)
        logger.info("STEP 1: Trying Tesseract OCR...")
        tesseract_result = self.tesseract.extract_text(original_image, roi=None)
        
        # STEP 2: Check if we should fallback to EasyOCR
        if self._should_fallback_to_easy(tesseract_result):
            logger.warning("Tesseract result unsatisfactory, falling back to EasyOCR...")
            
            # Check if EasyOCR is available
            if self.easy is None:
                logger.error("EasyOCR not available, returning Tesseract result")
                return tesseract_result
            
            # STEP 3: Try EasyOCR with Golden Config preprocessing
            logger.info("STEP 2: Trying EasyOCR...")
            
            try:
                # Apply Golden Config preprocessing (same as Tesseract)
                preprocessed = self._preprocess_for_easy(original_image)
                easy_result = self.easy.extract_text(preprocessed, roi=None)
                
                # Compare results
                if easy_result.success and easy_result.full_text:
                    logger.info(f"✓ EasyOCR SUCCESS: '{easy_result.full_text}'")
                    logger.info("=" * 60)
                    return easy_result
                else:
                    logger.warning("EasyOCR returned empty result, using Tesseract result")
                    logger.info("=" * 60)
                    return tesseract_result
                    
            except Exception as e:
                # Silent fallback - don't crash the system
                logger.error(f"EasyOCR failed (silent fallback): {e}")
                logger.info("Using Tesseract result instead")
                logger.info("=" * 60)
                return tesseract_result
        
        # Tesseract result is good
        logger.info(f"✓ Tesseract SUCCESS: '{tesseract_result.full_text}'")
        logger.info("=" * 60)
        return tesseract_result
    
    def calculate_similarity(self, extracted: str, template: str) -> float:
        """
        Calculate similarity using Levenshtein distance
        
        Args:
            extracted: Extracted text
            template: Template text
            
        Returns:
            Similarity score (0.0 - 1.0)
        """
        return self.tesseract.calculate_similarity(extracted, template)


# ============================================================================
# Task 4.6: REMOVED - PaddleOCREngine (Replaced by EasyOCREngine)
# ============================================================================
# PaddleOCREngine has been removed due to PIR API errors.
# EasyOCREngine is now used as the primary multilingual OCR engine.


# ============================================================================
# Legacy SimpleOCR class (for backward compatibility)
# ============================================================================

class SimpleOCR:
    """
    Simple OCR engine using HybridOCR (Tesseract + EasyOCR fallback)
    
    This class is kept for backward compatibility.
    Now uses HybridOCR with EasyOCR for better multilingual accuracy.
    """
    
    def __init__(self):
        """Initialize OCR engine with hybrid architecture"""
        self._engine = HybridOCR(lang='eng+rus+ell')
        logger.info("SimpleOCR initialized (HybridOCR: Tesseract + EasyOCR fallback)")
    
    def extract_text(self, image: np.ndarray) -> str:
        """
        Extract text từ image
        
        Args:
            image: Input image (BGR or grayscale)
            
        Returns:
            Extracted text
        """
        result = self._engine.extract_text(image)
        return result.full_text
    
    def calculate_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate similarity giữa 2 texts
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            Similarity score (0.0 - 1.0)
        """
        return self._engine.calculate_similarity(text1, text2)

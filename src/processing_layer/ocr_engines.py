"""
OCR Engines Module - Multilingual Text Recognition

This module provides OCR functionality with support for multiple engines:
- EasyOCR: Primary engine for multilingual text (English, Russian, Chinese)
- Tesseract: Fallback engine for fast, lightweight OCR

Architecture:
- HybridOCR: Intelligent fallback from EasyOCR to Tesseract
- Integrated with image_processor for Golden Config preprocessing
- Performance target: < 1s per ROI

Supported Languages:
- English (en/eng)
- Russian (ru/rus)
- Chinese Simplified (ch_sim/chi_sim)

Author: OCR Engine Specialist
Version: 1.0.0
"""

import os
# CRITICAL: Configure environment BEFORE importing paddle/paddleocr
# Fix NumPy < 2.0 compatibility and hide warnings
os.environ['FLAGS_enable_pir_api'] = '0'  # Disable PIR API (NotImplementedError fix)
os.environ['FLAGS_onednn_verbose'] = '0'  # Hide oneDNN verbose logging
os.environ['FLAGS_use_mkldnn'] = '0'      # Disable MKL-DNN to avoid CPU conflicts

import time
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, List, Tuple
from pathlib import Path
import cv2
import numpy as np
import pytesseract

# Import Golden Config preprocessing pipeline
from .image_processor import preprocess_for_ocr, validate_image_quality

logger = logging.getLogger(__name__)


# ============================================================================
# Data Structures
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
        language_detected: Detected language (optional)
        original_image_shape: Original image dimensions (height, width) before preprocessing
        processed_image_shape: Processed image dimensions (height, width) after preprocessing
    """
    full_text: str
    regions: List[TextRegion] = field(default_factory=list)
    processing_time: float = 0.0
    success: bool = True
    error_message: Optional[str] = None
    language_detected: Optional[str] = None
    original_image_shape: Optional[Tuple[int, int]] = None  # (height, width)
    processed_image_shape: Optional[Tuple[int, int]] = None  # (height, width)


# ============================================================================
# OCREngine Abstract Base Class
# ============================================================================

class OCREngine(ABC):
    """
    Abstract base class for OCR engines
    
    Provides interface for text extraction and similarity calculation.
    Concrete implementations: EasyOCREngine, TesseractOCR, HybridOCR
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
            
        Performance: < 1s per ROI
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
# EasyOCR Implementation (Primary Engine)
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
    
    Language Mapping:
    - 'ell' (Tesseract) → 'el' (EasyOCR) - FIXED
    - 'eng' → 'en'
    - 'rus' → 'ru'
    - 'chi_sim' → 'ch_sim'
    
    Use case: Multilingual labels (English, Russian, Chinese)
    """
    
    def __init__(self, lang_list: List[str] = None, use_gpu: bool = False):
        """
        Initialize EasyOCR
        
        Args:
            lang_list: List of language codes (e.g., ['ch_sim', 'ch_tra', 'en'])
                      Default: ['ch_sim', 'ch_tra', 'en'] for Traditional + Simplified Chinese
            use_gpu: Whether to use GPU acceleration
        """
        if lang_list is None:
            # Default: Traditional Chinese, Simplified Chinese, English
            # CRITICAL: ch_tra MUST come first for Decathlon labels (越南製造)
            lang_list = ['ch_tra', 'ch_sim', 'en']
        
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
            is_valid, error_msg = validate_image_quality(image)
            if not is_valid:
                logger.warning(f"Image validation failed: {error_msg}")
                return OCRResult(
                    full_text="",
                    success=False,
                    error_message=error_msg,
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
                success=True,
                language_detected='multilingual'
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


# ============================================================================
# Tesseract Implementation (Fallback Engine)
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
    
    Use case: Clear printed labels, simple text, fallback engine
    """
    
    def __init__(self, lang: str = 'eng', config: str = '--psm 3 --oem 3'):
        """
        Initialize Tesseract OCR
        
        Args:
            lang: Language code (default 'eng')
                  Examples: 'eng', 'eng+rus', 'eng+chi_sim+rus'
            config: Tesseract configuration string
                   --psm 3: Automatic page segmentation with OSD
                   --oem 3: Default OCR Engine Mode
        """
        self.lang = lang
        self.config = config
        logger.info(f"TesseractOCR initialized (lang={lang}, config={config})")
    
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
    
    def extract_text(self, image: np.ndarray, roi: Optional[ROI] = None) -> OCRResult:
        """
        Extract text using Tesseract
        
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
            is_valid, error_msg = validate_image_quality(image)
            if not is_valid:
                logger.warning(f"Image validation failed: {error_msg}")
                return OCRResult(
                    full_text="",
                    success=False,
                    error_message=error_msg,
                    processing_time=time.time() - start_time
                )
            
            # Preprocess for OCR using Golden Config pipeline
            processed = preprocess_for_ocr(image, save_debug=True)
            
            # Extract text with detailed data
            data = pytesseract.image_to_data(
                processed,
                lang=self.lang,
                config=self.config,
                output_type=pytesseract.Output.DICT
            )
            
            # Parse results
            regions = []
            full_text_parts = []
            confidences = []
            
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
                    full_text_parts.append(text_part)
                    confidences.append(conf)
            
            full_text = ' '.join(full_text_parts)
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
            processing_time = time.time() - start_time
            
            # Check for garbage
            if self._is_garbage_text(full_text, avg_confidence / 100.0):
                logger.warning(f"Garbage output detected: '{full_text}'")
                return OCRResult(
                    full_text="",
                    success=False,
                    error_message="Garbage text detected",
                    processing_time=processing_time
                )
            
            logger.info(f"Tesseract extracted: '{full_text}' "
                       f"(confidence: {avg_confidence:.1f}%, time: {processing_time:.3f}s)")
            
            return OCRResult(
                full_text=full_text,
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


# ============================================================================
# HybridOCR - Intelligent Fallback Architecture
# ============================================================================

class HybridOCR(OCREngine):
    """
    Hybrid OCR engine with intelligent fallback
    
    Architecture:
    1. Try EasyOCR first (best for multilingual)
    2. If confidence < 60% or empty → fallback to Tesseract
    3. Both engines use Golden Config preprocessing
    
    Language Mapping:
    - Automatically maps Tesseract codes to EasyOCR codes
    - Fixes 'ell' → 'el' mapping issue
    - Handles Chinese compatibility rules
    
    Use case: Production system requiring high accuracy
    """
    
    def __init__(self, lang: str = 'eng', use_gpu: bool = False):
        """
        Initialize Hybrid OCR with both engines
        
        Args:
            lang: Language code for Tesseract (e.g., 'eng+rus+chi_sim')
            use_gpu: Whether to use GPU for EasyOCR
        """
        self.lang = lang
        self.use_gpu = use_gpu
        
        # Initialize EasyOCR (primary)
        easy_langs = self._map_lang_to_easy(lang)
        self._easy = None  # Lazy initialization
        self._easy_langs = easy_langs
        
        # Initialize Tesseract (fallback)
        self.tesseract = TesseractOCR(lang=lang)
        
        logger.info(f"HybridOCR initialized (EasyOCR primary: {easy_langs}, Tesseract fallback: {lang})")
    
    @property
    def easy(self):
        """Lazy initialization of EasyOCR"""
        if self._easy is None:
            try:
                self._easy = EasyOCREngine(lang_list=self._easy_langs, use_gpu=self.use_gpu)
                logger.info(f"EasyOCR initialized on-demand")
            except Exception as e:
                logger.error(f"Failed to initialize EasyOCR: {e}")
                self._easy = None
        return self._easy
    
    def _map_lang_to_easy(self, tesseract_lang: str) -> List[str]:
        """
        Map Tesseract language codes to EasyOCR language codes
        
        CRITICAL FIXES:
        1. 'ell' → 'el' (Greek mapping fix)
        2. Chinese MUST be paired with English only: ['ch_sim', 'en']
        3. Russian can be combined with English: ['en', 'ru']
        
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
            'ell': 'el',  # FIXED: Greek mapping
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
    
    def _should_fallback_to_tesseract(
        self, 
        easy_result: OCRResult, 
        confidence_threshold: float = 60.0
    ) -> bool:
        """
        Determine if we should fallback to Tesseract
        
        Args:
            easy_result: Result from EasyOCR
            confidence_threshold: Minimum acceptable confidence (default 60%)
        
        Returns:
            True if should fallback to Tesseract
        """
        # Fallback if EasyOCR failed
        if not easy_result.success:
            logger.info("Fallback reason: EasyOCR failed")
            return True
        
        # Fallback if no text extracted
        if not easy_result.full_text or len(easy_result.full_text.strip()) == 0:
            logger.info("Fallback reason: No text extracted")
            return True
        
        # Calculate average confidence from regions
        if easy_result.regions:
            avg_confidence = sum(r.confidence for r in easy_result.regions) / len(easy_result.regions)
            avg_confidence_pct = avg_confidence * 100
            
            if avg_confidence_pct < confidence_threshold:
                logger.info(f"Fallback reason: Low confidence ({avg_confidence_pct:.1f}% < {confidence_threshold}%)")
                return True
        
        return False
    
    def extract_text(self, image: np.ndarray, roi: Optional[ROI] = None) -> OCRResult:
        """
        Extract text with intelligent fallback and Double-Pass OCR for multilingual
        
        Double-Pass Strategy (for Chinese + Russian):
        1. Pass 1 (EasyOCR): Extract Chinese + English with ['ch_sim', 'en']
        2. Pass 2 (Tesseract): Extract Russian with lang='rus'
        3. Merge results intelligently
        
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
        
        # Detect if we need Double-Pass OCR (Chinese + Russian)
        has_chinese = any(lang in self.lang for lang in ['chi_sim', 'ch_sim'])
        has_russian = 'rus' in self.lang or 'ru' in self.lang
        needs_double_pass = has_chinese and has_russian
        
        if needs_double_pass:
            logger.info("=" * 60)
            logger.info("DOUBLE-PASS OCR DETECTED: Chinese + Russian")
            logger.info("Pass 1: EasyOCR for Chinese/English")
            logger.info("Pass 2: Tesseract for Russian")
            logger.info("=" * 60)
            return self._extract_text_double_pass(original_image, start_time)
        
        # Standard single-pass extraction
        logger.info("=" * 60)
        logger.info("STEP 1: Trying EasyOCR (primary)...")
        
        try:
            if self.easy is not None:
                # FORCE 3X UPSCALE FOR TESTING - Always use aggressive preprocessing
                from .image_processor import preprocess_for_ocr_aggressive
                preprocessed = preprocess_for_ocr_aggressive(original_image, save_debug=True, debug_prefix="easyocr")
                logger.info("FORCED: Using aggressive preprocessing (3x upscale) for all text")
                logger.info(f"FORCED: Original shape: {original_image.shape}")
                logger.info(f"FORCED: Processed shape: {preprocessed.shape}")
                
                easy_result = self.easy.extract_text(preprocessed, roi=None)
                
                # Store image shapes in result
                if easy_result.success:
                    easy_result.original_image_shape = (original_image.shape[0], original_image.shape[1])
                    easy_result.processed_image_shape = (preprocessed.shape[0], preprocessed.shape[1])
                    logger.info(f"STORED: original_image_shape = {easy_result.original_image_shape}")
                    logger.info(f"STORED: processed_image_shape = {easy_result.processed_image_shape}")
                
                # Check if we should fallback
                if not self._should_fallback_to_tesseract(easy_result):
                    logger.info(f"✓ EasyOCR SUCCESS: '{easy_result.full_text}'")
                    logger.info("=" * 60)
                    return easy_result
                else:
                    logger.warning("EasyOCR result unsatisfactory, falling back to Tesseract...")
            else:
                logger.warning("EasyOCR not available, using Tesseract directly")
        except Exception as e:
            logger.error(f"EasyOCR failed: {e}, falling back to Tesseract")
        
        # STEP 2: Fallback to Tesseract
        logger.info("STEP 2: Trying Tesseract (fallback)...")
        tesseract_result = self.tesseract.extract_text(original_image, roi=None)
        
        if tesseract_result.success:
            logger.info(f"✓ Tesseract SUCCESS: '{tesseract_result.full_text}'")
        else:
            logger.warning(f"✗ Tesseract FAILED: {tesseract_result.error_message}")
        
        logger.info("=" * 60)
        return tesseract_result
    
    def _extract_text_double_pass(self, image: np.ndarray, start_time: float) -> OCRResult:
        """
        Double-Pass OCR for Chinese + Russian multilingual text
        
        Strategy:
        1. Pass 1 (EasyOCR): Extract Chinese + English with aggressive preprocessing
        2. Pass 2 (Tesseract): Extract Russian Cyrillic with standard preprocessing
        3. Merge results by combining unique text regions
        
        Args:
            image: Input image
            start_time: Start time for performance tracking
            
        Returns:
            Merged OCRResult from both passes
        """
        all_regions = []
        all_text_parts = []
        
        # Store original image shape
        original_shape = image.shape
        processed_shape = None  # Will be set from Pass 1 (aggressive preprocessing)
        
        # PASS 1: EasyOCR for Chinese + English
        logger.info("PASS 1: EasyOCR (Chinese + English)...")
        try:
            if self.easy is not None:
                # Use aggressive preprocessing for Chinese
                from .image_processor import preprocess_for_ocr_aggressive
                preprocessed_chinese = preprocess_for_ocr_aggressive(
                    image, 
                    save_debug=True, 
                    debug_prefix="pass1_chinese"
                )
                # Capture processed shape from Pass 1 (3x upscale)
                processed_shape = preprocessed_chinese.shape
                logger.info(f"Applied aggressive preprocessing (3x upscale) for Chinese: {original_shape} → {processed_shape}")
                
                easy_result = self.easy.extract_text(preprocessed_chinese, roi=None)
                
                if easy_result.success and easy_result.full_text:
                    logger.info(f"✓ Pass 1 SUCCESS: '{easy_result.full_text}'")
                    logger.info(f"   Confidence: {self._get_avg_confidence(easy_result)*100:.1f}%")
                    logger.info(f"   Regions: {len(easy_result.regions)}")
                    all_regions.extend(easy_result.regions)
                    all_text_parts.append(easy_result.full_text)
                else:
                    logger.warning(f"✗ Pass 1 FAILED: {easy_result.error_message}")
            else:
                logger.warning("EasyOCR not available for Pass 1")
        except Exception as e:
            logger.error(f"Pass 1 (EasyOCR) failed: {e}")
        
        # PASS 2: Tesseract for Russian
        logger.info("PASS 2: Tesseract (Russian)...")
        try:
            # Create Tesseract instance with Russian only
            tesseract_russian = TesseractOCR(lang='rus', config='--psm 3 --oem 3')
            
            # Use standard preprocessing for Russian
            preprocessed_russian = preprocess_for_ocr(
                image, 
                save_debug=True, 
                debug_prefix="pass2_russian"
            )
            logger.info("Applied standard preprocessing (2x upscale) for Russian")
            
            russian_result = tesseract_russian.extract_text(preprocessed_russian, roi=None)
            
            if russian_result.success and russian_result.full_text:
                logger.info(f"✓ Pass 2 SUCCESS: '{russian_result.full_text}'")
                logger.info(f"   Confidence: {self._get_avg_confidence(russian_result)*100:.1f}%")
                logger.info(f"   Regions: {len(russian_result.regions)}")
                all_regions.extend(russian_result.regions)
                all_text_parts.append(russian_result.full_text)
            else:
                logger.warning(f"✗ Pass 2 FAILED: {russian_result.error_message}")
        except Exception as e:
            logger.error(f"Pass 2 (Tesseract Russian) failed: {e}")
        
        # MERGE RESULTS
        processing_time = time.time() - start_time
        
        if not all_text_parts:
            logger.error("Both passes failed - no text extracted")
            return OCRResult(
                full_text="",
                regions=[],
                processing_time=processing_time,
                success=False,
                error_message="Both EasyOCR and Tesseract passes failed",
                original_image_shape=(original_shape[0], original_shape[1]),
                processed_image_shape=None
            )
        
        # Combine text parts with space separator
        merged_text = ' '.join(all_text_parts)
        
        # Calculate merged confidence
        avg_confidence = self._get_avg_confidence_from_regions(all_regions)
        
        logger.info("=" * 60)
        logger.info(f"DOUBLE-PASS MERGE COMPLETE:")
        logger.info(f"  Original size: {original_shape[1]}x{original_shape[0]}")
        if processed_shape:
            logger.info(f"  Processed size: {processed_shape[1]}x{processed_shape[0]} (3x upscale)")
        logger.info(f"  Final text: '{merged_text}'")
        logger.info(f"  Total regions: {len(all_regions)}")
        logger.info(f"  Average confidence: {avg_confidence*100:.1f}%")
        logger.info(f"  Processing time: {processing_time:.3f}s")
        logger.info("=" * 60)
        
        return OCRResult(
            full_text=merged_text,
            regions=all_regions,
            processing_time=processing_time,
            success=True,
            language_detected='multilingual_double_pass',
            original_image_shape=(original_shape[0], original_shape[1]),
            processed_image_shape=(processed_shape[0], processed_shape[1]) if processed_shape is not None else None
        )
    
    def _get_avg_confidence(self, result: OCRResult) -> float:
        """Get average confidence from OCRResult"""
        if not result.regions:
            return 0.0
        return sum(r.confidence for r in result.regions) / len(result.regions)
    
    def _get_avg_confidence_from_regions(self, regions: List[TextRegion]) -> float:
        """Get average confidence from list of TextRegions"""
        if not regions:
            return 0.0
        return sum(r.confidence for r in regions) / len(regions)
    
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


# ============================================================================
# Convenience Function
# ============================================================================

def recognize_text(
    image: np.ndarray, 
    lang: str = 'eng',
    engine: str = 'hybrid',
    use_gpu: bool = False
) -> OCRResult:
    """
    Convenience function for text recognition
    
    Args:
        image: Input image
        lang: Language code (Tesseract format: 'eng', 'eng+rus', etc.)
        engine: Engine to use ('hybrid', 'easyocr', 'tesseract')
        use_gpu: Whether to use GPU for EasyOCR
    
    Returns:
        OCRResult with extracted text
    
    Example:
        >>> result = recognize_text(image, lang='eng+rus', engine='hybrid')
        >>> print(result.full_text)
    """
    if engine == 'hybrid':
        ocr = HybridOCR(lang=lang, use_gpu=use_gpu)
    elif engine == 'easyocr':
        # Map Tesseract lang to EasyOCR
        easy_langs = HybridOCR(lang=lang)._map_lang_to_easy(lang)
        ocr = EasyOCREngine(lang_list=easy_langs, use_gpu=use_gpu)
    elif engine == 'tesseract':
        ocr = TesseractOCR(lang=lang)
    else:
        raise ValueError(f"Unknown engine: {engine}. Use 'hybrid', 'easyocr', or 'tesseract'")
    
    return ocr.extract_text(image)


# ============================================================================
# Module Information
# ============================================================================

__all__ = [
    'OCREngine',
    'EasyOCREngine',
    'TesseractOCR',
    'HybridOCR',
    'OCRResult',
    'TextRegion',
    'ROI',
    'recognize_text'
]

__version__ = '1.0.0'
__author__ = 'OCR Engine Specialist'

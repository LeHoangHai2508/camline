"""
Image Preprocessing Module for OCR - Golden Config Implementation

This module provides specialized image preprocessing for OCR engines.
The Golden Config pipeline transforms small, blurry ROI images into sharp,
high-contrast images optimized for text recognition.

Golden Config Pipeline:
1. Upscale 2x with Lanczos4 interpolation (highest quality edge preservation)
2. Sharpen with specialized kernel (restore edges after upscaling)
3. Convert to grayscale and apply CLAHE (clipLimit=2.0)
4. Otsu adaptive thresholding (automatic optimal threshold)

Performance Target: < 500ms per image
Debug: Saves intermediate images to temp/debug_ocr/

Author: Image Processing Specialist
Version: 1.0.0
"""

import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Tuple
import cv2
import numpy as np

logger = logging.getLogger(__name__)


# ============================================================================
# Golden Config Preprocessing Pipeline
# ============================================================================

def preprocess_for_ocr(
    image: np.ndarray,
    save_debug: bool = True,
    debug_prefix: str = ""
) -> np.ndarray:
    """
    Preprocess image for optimal OCR using Golden Config pipeline
    
    CRITICAL: Small ROIs (200px width) need upscaling for OCR to work!
    
    Golden Config Steps:
    1. Convert to grayscale
    2. **UPSCALE 2x with LANCZOS4** - Highest quality edge preservation
    3. **SHARPEN** - Restore edges after upscaling
    4. Light denoise (median blur 3x3)
    5. CLAHE for contrast enhancement (clipLimit=2.0)
    6. Otsu adaptive threshold (automatic optimal threshold)
    7. **NO DILATION** - Keep characters thin and separated
    
    Args:
        image: Input image (BGR or grayscale, may be small ROI ~200px)
        save_debug: Whether to save intermediate debug images
        debug_prefix: Prefix for debug filenames (e.g., "roi_123")
        
    Returns:
        Preprocessed binary image (upscaled 2x, thin strokes, high contrast)
        
    Performance:
        - Target: < 500ms per image
        - Typical: 100-200ms for 200x100 ROI
        
    Example:
        >>> roi_image = cv2.imread('small_roi.jpg')
        >>> processed = preprocess_for_ocr(roi_image)
        >>> # processed is now 2x larger with sharp text edges
    """
    # Validate input
    if image is None or image.size == 0:
        logger.error("Empty or invalid image provided")
        return np.zeros((100, 100), dtype=np.uint8)
    
    # STEP 1: Convert to grayscale if needed
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image.copy()
    
    if save_debug:
        _save_debug_image(gray, '1_grayscale_original', debug_prefix)
    
    logger.debug(f"Input image shape: {gray.shape}")
    
    # STEP 2: UPSCALE 2x with LANCZOS4 - HIGHEST QUALITY!
    # LANCZOS4 preserves sharp edges better than CUBIC
    # This is CRITICAL for small ROIs (200px → 400px)
    upscaled = cv2.resize(
        gray, 
        None, 
        fx=2.0, 
        fy=2.0, 
        interpolation=cv2.INTER_LANCZOS4
    )
    
    if save_debug:
        _save_debug_image(upscaled, '2_upscaled_2x_lanczos', debug_prefix)
    
    logger.debug(f"Upscaled from {gray.shape} to {upscaled.shape} (LANCZOS4)")
    
    # STEP 3: SHARPEN - Restore edges after upscaling
    # Sharpening kernel enhances text edges
    sharpen_kernel = np.array([
        [-1, -1, -1],
        [-1,  9, -1],
        [-1, -1, -1]
    ], dtype=np.float32)
    
    sharpened = cv2.filter2D(upscaled, -1, sharpen_kernel)
    
    if save_debug:
        _save_debug_image(sharpened, '3_sharpened', debug_prefix)
    
    # STEP 4: Light denoise - Remove salt-and-pepper noise
    # Median blur preserves edges while removing noise
    denoised = cv2.medianBlur(sharpened, 3)
    
    if save_debug:
        _save_debug_image(denoised, '4_denoised', debug_prefix)
    
    # STEP 5: CLAHE for contrast enhancement
    # Adaptive histogram equalization improves text visibility
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)
    
    if save_debug:
        _save_debug_image(enhanced, '5_clahe', debug_prefix)
    
    # STEP 6: Otsu adaptive threshold
    # Automatically finds optimal threshold - simpler and more robust
    _, binary = cv2.threshold(
        enhanced, 
        0, 
        255, 
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    
    if save_debug:
        _save_debug_image(binary, '6_binary_otsu_final', debug_prefix)
    
    logger.debug(f"Final preprocessed image shape: {binary.shape}")
    
    # NO DILATION - Characters are already clear after upscaling
    # NO FINAL BLUR - Keep characters separated
    
    return binary


def preprocess_for_ocr_fast(image: np.ndarray) -> np.ndarray:
    """
    Fast preprocessing without debug output (for production use)
    
    Same Golden Config pipeline but without intermediate image saving.
    Use this in production for maximum performance.
    
    Args:
        image: Input image (BGR or grayscale)
        
    Returns:
        Preprocessed binary image
        
    Performance:
        - Target: < 200ms per image
        - No I/O overhead from debug image saving
    """
    return preprocess_for_ocr(image, save_debug=False)


# ============================================================================
# Utility Functions
# ============================================================================

def _save_debug_image(
    image: np.ndarray, 
    stage: str, 
    prefix: str = ""
) -> None:
    """
    Save intermediate image for debugging
    
    Args:
        image: Image to save
        stage: Processing stage name (e.g., '1_grayscale_original')
        prefix: Optional prefix for filename (e.g., 'roi_123')
    """
    try:
        # Create debug directory
        debug_dir = Path('temp/debug_ocr')
        debug_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        prefix_str = f"{prefix}_" if prefix else ""
        filename = f"ocr_debug_{timestamp}_{prefix_str}{stage}.png"
        filepath = debug_dir / filename
        
        # Save image
        cv2.imwrite(str(filepath), image)
        logger.debug(f"Saved debug image: {filepath}")
        
    except Exception as e:
        logger.warning(f"Failed to save debug image: {e}")


def validate_image_quality(image: np.ndarray) -> Tuple[bool, str]:
    """
    Validate if image is suitable for OCR processing
    
    Checks:
    - Image is not empty
    - Image is not blank (all white or all black)
    - Image has sufficient size (min 50x50 pixels)
    
    Args:
        image: Input image to validate
        
    Returns:
        Tuple of (is_valid, error_message)
        - is_valid: True if image passes all checks
        - error_message: Description of issue if invalid, empty string if valid
        
    Example:
        >>> is_valid, error = validate_image_quality(roi_image)
        >>> if not is_valid:
        >>>     logger.error(f"Invalid image: {error}")
    """
    # Check if image is empty
    if image is None or image.size == 0:
        return False, "Empty or invalid image"
    
    # Check minimum size
    height, width = image.shape[:2]
    if height < 50 or width < 50:
        return False, f"Image too small ({width}x{height}), minimum 50x50 required"
    
    # Check if image is blank (all white or all black)
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image
    
    mean_intensity = np.mean(gray)
    if mean_intensity < 10:
        return False, f"Image appears blank (too dark, mean intensity: {mean_intensity:.1f})"
    if mean_intensity > 245:
        return False, f"Image appears blank (too bright, mean intensity: {mean_intensity:.1f})"
    
    # All checks passed
    return True, ""


def get_image_stats(image: np.ndarray) -> dict:
    """
    Get statistical information about image
    
    Useful for debugging and quality assessment.
    
    Args:
        image: Input image
        
    Returns:
        Dictionary with image statistics:
        - shape: Image dimensions (height, width, channels)
        - mean: Mean pixel intensity
        - std: Standard deviation of pixel intensity
        - min: Minimum pixel value
        - max: Maximum pixel value
        - dtype: Data type
        
    Example:
        >>> stats = get_image_stats(roi_image)
        >>> logger.info(f"Image stats: {stats}")
    """
    if image is None or image.size == 0:
        return {
            'shape': (0, 0),
            'mean': 0.0,
            'std': 0.0,
            'min': 0,
            'max': 0,
            'dtype': 'unknown'
        }
    
    # Convert to grayscale for statistics
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image
    
    return {
        'shape': image.shape,
        'mean': float(np.mean(gray)),
        'std': float(np.std(gray)),
        'min': int(np.min(gray)),
        'max': int(np.max(gray)),
        'dtype': str(image.dtype)
    }


# ============================================================================
# Advanced Preprocessing Variants (Optional)
# ============================================================================

def preprocess_for_ocr_aggressive(
    image: np.ndarray,
    save_debug: bool = True,
    debug_prefix: str = ""
) -> np.ndarray:
    """
    Aggressive preprocessing for very poor quality images
    
    Uses stronger enhancement:
    - 3x upscaling instead of 2x
    - Stronger sharpening
    - Higher CLAHE clip limit (3.0)
    
    Use this only when standard preprocessing fails.
    Specifically designed for Chinese text with complex characters.
    
    Args:
        image: Input image
        save_debug: Whether to save intermediate debug images
        debug_prefix: Prefix for debug filenames (e.g., "roi_123")
        
    Returns:
        Preprocessed binary image
        
    Warning:
        May introduce artifacts on good quality images.
        Use standard preprocess_for_ocr() first.
    """
    # Convert to grayscale
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image.copy()
    
    if save_debug:
        _save_debug_image(gray, '1_grayscale_aggressive', debug_prefix)
    
    # AGGRESSIVE: 3x upscaling
    upscaled = cv2.resize(
        gray, 
        None, 
        fx=3.0, 
        fy=3.0, 
        interpolation=cv2.INTER_LANCZOS4
    )
    
    # Log upscale confirmation
    logger.info(f"Aggressive upscale: {gray.shape} → {upscaled.shape} (3x)")
    
    if save_debug:
        _save_debug_image(upscaled, '2_upscaled_3x_aggressive', debug_prefix)
    
    # AGGRESSIVE: Stronger sharpening
    sharpen_kernel = np.array([
        [-1, -2, -1],
        [-2, 13, -2],
        [-1, -2, -1]
    ], dtype=np.float32)
    sharpened = cv2.filter2D(upscaled, -1, sharpen_kernel)
    
    if save_debug:
        _save_debug_image(sharpened, '3_sharpened_aggressive', debug_prefix)
    
    # Denoise
    denoised = cv2.medianBlur(sharpened, 3)
    
    if save_debug:
        _save_debug_image(denoised, '4_denoised_aggressive', debug_prefix)
    
    # AGGRESSIVE: Higher CLAHE clip limit
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)
    
    if save_debug:
        _save_debug_image(enhanced, '5_clahe_3.0_aggressive', debug_prefix)
    
    # Otsu threshold
    _, binary = cv2.threshold(
        enhanced, 
        0, 
        255, 
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    
    if save_debug:
        _save_debug_image(binary, '6_binary_otsu_aggressive_final', debug_prefix)
    
    logger.info("Applied aggressive preprocessing (3x upscale, stronger enhancement)")
    
    return binary


def preprocess_for_ocr_minimal(image: np.ndarray) -> np.ndarray:
    """
    Minimal preprocessing for high-quality images
    
    Uses lighter enhancement:
    - No upscaling (for already large images)
    - Light sharpening only
    - Standard CLAHE
    
    Use this for high-resolution images (>800px width).
    
    Args:
        image: Input image (high resolution)
        
    Returns:
        Preprocessed binary image
    """
    # Convert to grayscale
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image.copy()
    
    # Light sharpening (no upscaling)
    sharpen_kernel = np.array([
        [0, -1, 0],
        [-1, 5, -1],
        [0, -1, 0]
    ], dtype=np.float32)
    sharpened = cv2.filter2D(gray, -1, sharpen_kernel)
    
    # CLAHE
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(sharpened)
    
    # Otsu threshold
    _, binary = cv2.threshold(
        enhanced, 
        0, 
        255, 
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    
    logger.info("Applied minimal preprocessing (no upscaling)")
    
    return binary


# ============================================================================
# Module Information
# ============================================================================

__all__ = [
    'preprocess_for_ocr',
    'preprocess_for_ocr_fast',
    'preprocess_for_ocr_aggressive',
    'preprocess_for_ocr_minimal',
    'validate_image_quality',
    'get_image_stats'
]

__version__ = '1.0.0'
__author__ = 'Image Processing Specialist'

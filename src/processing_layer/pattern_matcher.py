"""
Pattern Matcher Module

Thực hiện template matching sử dụng OpenCV để so khớp pattern hình ảnh
với template. Hỗ trợ multi-scale matching và orientation detection.

Performance target: < 300ms per image
"""

import time
from dataclasses import dataclass
from typing import Optional, List, Tuple
import cv2
import numpy as np


@dataclass
class MatchResult:
    """
    Kết quả của pattern matching operation
    
    Attributes:
        score: Match score (0.0 - 1.0), 1.0 là perfect match
        position: (x, y) top-left corner của matched region
        orientation: Rotation angle in degrees
        matched: True nếu score >= threshold
        processing_time: Thời gian xử lý (seconds)
        error_message: Error message nếu có lỗi
    """
    score: float
    position: Tuple[int, int]
    orientation: float
    matched: bool
    processing_time: float
    error_message: Optional[str] = None


class PatternMatcher:
    """
    Thực hiện template matching sử dụng OpenCV
    
    Hỗ trợ:
    - Basic template matching với configurable method
    - Multi-scale matching để handle size variations
    - Orientation detection để phát hiện rotation
    
    Performance: < 300ms per image
    """
    
    def __init__(self, method: int = cv2.TM_CCOEFF_NORMED):
        """
        Khởi tạo PatternMatcher
        
        Args:
            method: OpenCV template matching method
                   - cv2.TM_CCOEFF_NORMED: Correlation coefficient (recommended)
                   - cv2.TM_CCORR_NORMED: Cross-correlation
                   - cv2.TM_SQDIFF_NORMED: Squared difference (inverted score)
        """
        self.method = method
        
    def match(self, image: np.ndarray, template: np.ndarray, 
              threshold: float = 0.85) -> MatchResult:
        """
        Thực hiện template matching
        
        Args:
            image: Input image (captured from camera)
            template: Template image để so sánh
            threshold: Match threshold (0.0 - 1.0), default 0.85
            
        Returns:
            MatchResult object chứa match score, position, orientation
            
        Performance: < 300ms
        
        Optimization techniques:
        - Resize images to optimal size (balance speed vs accuracy)
        - Use pyramid matching for large images
        - ROI-based matching nếu có thông tin vị trí
        """
        start_time = time.time()
        
        try:
            # Validate inputs
            if image is None or template is None:
                return MatchResult(
                    score=0.0,
                    position=(0, 0),
                    orientation=0.0,
                    matched=False,
                    processing_time=time.time() - start_time,
                    error_message="Image or template is None"
                )
            
            if image.size == 0 or template.size == 0:
                return MatchResult(
                    score=0.0,
                    position=(0, 0),
                    orientation=0.0,
                    matched=False,
                    processing_time=time.time() - start_time,
                    error_message="Image or template is empty"
                )
            
            # Check if template is larger than image
            if template.shape[0] > image.shape[0] or template.shape[1] > image.shape[1]:
                return MatchResult(
                    score=0.0,
                    position=(0, 0),
                    orientation=0.0,
                    matched=False,
                    processing_time=time.time() - start_time,
                    error_message="Template is larger than image"
                )
            
            # Convert to grayscale if needed
            if len(image.shape) == 3:
                image_gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                image_gray = image
                
            if len(template.shape) == 3:
                template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
            else:
                template_gray = template
            
            # Perform template matching
            result = cv2.matchTemplate(image_gray, template_gray, self.method)
            
            # Get best match location and score
            min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
            
            # For TM_SQDIFF_NORMED, lower values are better
            if self.method == cv2.TM_SQDIFF_NORMED:
                match_score = 1.0 - min_val
                match_location = min_loc
            else:
                match_score = max_val
                match_location = max_loc
            
            # Determine if matched based on threshold
            is_matched = match_score >= threshold
            
            # Calculate orientation (basic implementation, returns 0.0 for now)
            # Full orientation detection is implemented in detect_orientation()
            orientation = 0.0
            
            processing_time = time.time() - start_time
            
            return MatchResult(
                score=float(match_score),
                position=match_location,
                orientation=orientation,
                matched=is_matched,
                processing_time=processing_time,
                error_message=None
            )
            
        except Exception as e:
            processing_time = time.time() - start_time
            return MatchResult(
                score=0.0,
                position=(0, 0),
                orientation=0.0,
                matched=False,
                processing_time=processing_time,
                error_message=f"Pattern matching error: {str(e)}"
            )
    
    def multi_scale_match(self, image: np.ndarray, template: np.ndarray,
                          scales: List[float] = None, 
                          threshold: float = 0.85) -> MatchResult:
        """
        Thực hiện matching ở nhiều scales để handle size variations
        
        Args:
            image: Input image
            template: Template image
            scales: List of scale factors (e.g., [0.8, 1.0, 1.2])
                   Default: [0.8, 0.9, 1.0, 1.1, 1.2]
            threshold: Match threshold
            
        Returns:
            Best match result across all scales
            
        Performance: < 500ms (slower but more robust)
        """
        start_time = time.time()
        
        if scales is None:
            scales = [0.8, 0.9, 1.0, 1.1, 1.2]
        
        try:
            # Validate inputs
            if image is None or template is None:
                return MatchResult(
                    score=0.0,
                    position=(0, 0),
                    orientation=0.0,
                    matched=False,
                    processing_time=time.time() - start_time,
                    error_message="Image or template is None"
                )
            
            best_result = None
            best_score = -1.0
            best_scale = 1.0
            
            # Try matching at different scales
            for scale in scales:
                # Resize template
                scaled_width = int(template.shape[1] * scale)
                scaled_height = int(template.shape[0] * scale)
                
                # Skip if scaled template is too large or too small
                if (scaled_width > image.shape[1] or 
                    scaled_height > image.shape[0] or
                    scaled_width < 10 or 
                    scaled_height < 10):
                    continue
                
                scaled_template = cv2.resize(
                    template, 
                    (scaled_width, scaled_height),
                    interpolation=cv2.INTER_LINEAR
                )
                
                # Perform matching at this scale
                result = self.match(image, scaled_template, threshold)
                
                # Keep track of best result
                if result.score > best_score:
                    best_score = result.score
                    best_result = result
                    best_scale = scale
            
            # If no valid result found
            if best_result is None:
                return MatchResult(
                    score=0.0,
                    position=(0, 0),
                    orientation=0.0,
                    matched=False,
                    processing_time=time.time() - start_time,
                    error_message="No valid match found at any scale"
                )
            
            # Update processing time to total time
            best_result.processing_time = time.time() - start_time
            
            return best_result
            
        except Exception as e:
            processing_time = time.time() - start_time
            return MatchResult(
                score=0.0,
                position=(0, 0),
                orientation=0.0,
                matched=False,
                processing_time=processing_time,
                error_message=f"Multi-scale matching error: {str(e)}"
            )
    
    def detect_orientation(self, image: np.ndarray, template: np.ndarray) -> float:
        """
        Phát hiện góc xoay của pattern trong image
        
        Sử dụng feature matching (ORB) để detect orientation.
        Alternative approach: Hough transform cho line detection.
        
        Args:
            image: Input image
            template: Template image
            
        Returns:
            Rotation angle in degrees (0-360)
            Returns 0.0 nếu không detect được orientation
        """
        try:
            # Validate inputs
            if image is None or template is None:
                return 0.0
            
            if image.size == 0 or template.size == 0:
                return 0.0
            
            # Convert to grayscale if needed
            if len(image.shape) == 3:
                image_gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                image_gray = image
                
            if len(template.shape) == 3:
                template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
            else:
                template_gray = template
            
            # Initialize ORB detector
            orb = cv2.ORB_create(nfeatures=500)
            
            # Detect keypoints and compute descriptors
            kp1, des1 = orb.detectAndCompute(template_gray, None)
            kp2, des2 = orb.detectAndCompute(image_gray, None)
            
            # Check if descriptors were found
            if des1 is None or des2 is None:
                return 0.0
            
            if len(kp1) < 4 or len(kp2) < 4:
                return 0.0
            
            # Match features using BFMatcher
            bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
            matches = bf.match(des1, des2)
            
            # Need at least 4 matches to compute orientation
            if len(matches) < 4:
                return 0.0
            
            # Sort matches by distance
            matches = sorted(matches, key=lambda x: x.distance)
            
            # Use top matches to estimate orientation
            good_matches = matches[:min(50, len(matches))]
            
            # Extract matched keypoints
            src_pts = np.float32([kp1[m.queryIdx].pt for m in good_matches])
            dst_pts = np.float32([kp2[m.trainIdx].pt for m in good_matches])
            
            # Compute affine transformation
            # This gives us rotation, scale, and translation
            if len(src_pts) >= 3:
                # Use estimateAffinePartial2D for rotation + scale + translation
                M, inliers = cv2.estimateAffinePartial2D(src_pts, dst_pts)
                
                if M is not None:
                    # Extract rotation angle from affine matrix
                    # M = [[cos(θ)*s, -sin(θ)*s, tx],
                    #      [sin(θ)*s,  cos(θ)*s, ty]]
                    angle = np.arctan2(M[1, 0], M[0, 0])
                    angle_degrees = np.degrees(angle)
                    
                    # Normalize to 0-360 range
                    if angle_degrees < 0:
                        angle_degrees += 360
                    
                    return float(angle_degrees)
            
            return 0.0
            
        except Exception as e:
            # Return 0.0 on any error
            return 0.0

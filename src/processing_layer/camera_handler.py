"""
Camera Handler for Cam AI Dual-Camera Label Inspection System

Quản lý 2 cameras (Upper & Lower) với sequential capture và preprocessing.

Performance targets:
- Capture: < 50ms per camera
- Preprocessing: < 50ms per image
- Total dual capture + preprocessing: < 200ms

Features:
- Sequential capture (Upper → Lower) với timestamp synchronization
- Image preprocessing (noise reduction, contrast enhancement)
- Error handling và reconnection
- Camera status monitoring
"""

import cv2
import numpy as np
import logging
import time
from dataclasses import dataclass, field
from typing import Optional, Tuple
from datetime import datetime
from pathlib import Path


logger = logging.getLogger(__name__)


@dataclass
class CameraConfig:
    """
    Configuration cho camera
    
    Attributes:
        camera_id: Camera device ID (0 cho Upper, 1 cho Lower)
        resolution: (width, height) tuple
        fps: Frames per second
        exposure: Exposure value (-1 for auto)
        gain: Gain value
        auto_focus: Enable auto focus
    """
    camera_id: int
    resolution: Tuple[int, int] = (1920, 1080)
    fps: int = 30
    exposure: float = -1.0  # -1 = auto
    gain: float = 1.0
    auto_focus: bool = True


@dataclass
class CameraStatus:
    """
    Status của camera
    
    Attributes:
        connected: Camera có đang kết nối không
        last_capture_time: Thời điểm capture cuối cùng
        error_message: Error message nếu có
        frame_count: Số frames đã capture
    """
    connected: bool = False
    last_capture_time: Optional[datetime] = None
    error_message: Optional[str] = None
    frame_count: int = 0


@dataclass
class CaptureResult:
    """
    Kết quả capture từ một camera
    
    Attributes:
        success: Capture có thành công không
        image: Captured image (numpy array)
        timestamp: Thời điểm capture
        camera_id: ID của camera
        capture_time_ms: Thời gian capture (milliseconds)
        error_message: Error message nếu có
    """
    success: bool
    image: Optional[np.ndarray] = None
    timestamp: datetime = field(default_factory=datetime.now)
    camera_id: int = 0
    capture_time_ms: float = 0.0
    error_message: Optional[str] = None


@dataclass
class DualCaptureResult:
    """
    Kết quả capture từ cả 2 cameras
    
    Attributes:
        success: Cả 2 cameras capture thành công
        upper_result: Kết quả từ upper camera
        lower_result: Kết quả từ lower camera
        total_time_ms: Tổng thời gian capture + preprocessing
        synchronized: Timestamps có được synchronized không
    """
    success: bool
    upper_result: Optional[CaptureResult] = None
    lower_result: Optional[CaptureResult] = None
    total_time_ms: float = 0.0
    synchronized: bool = False


class CameraHandler:
    """
    Handler cho một camera device
    
    Quản lý connection, capture, và preprocessing cho một camera.
    """
    
    def __init__(self, config: CameraConfig):
        """
        Khởi tạo camera handler
        
        Args:
            config: CameraConfig object
        """
        self.config = config
        self.status = CameraStatus()
        self.cap: Optional[cv2.VideoCapture] = None
        
        logger.info(f"Initializing camera handler for camera {config.camera_id}")
    
    def connect(self) -> bool:
        """
        Kết nối với camera device
        
        Returns:
            True nếu kết nối thành công, False nếu thất bại
        """
        try:
            logger.info(f"Connecting to camera {self.config.camera_id}...")
            
            # Mở camera device
            self.cap = cv2.VideoCapture(self.config.camera_id)
            
            if not self.cap.isOpened():
                self.status.connected = False
                self.status.error_message = f"Cannot open camera {self.config.camera_id}"
                logger.error(self.status.error_message)
                return False
            
            # Configure camera settings
            self._configure_camera()
            
            # Test capture
            ret, frame = self.cap.read()
            if not ret or frame is None:
                self.status.connected = False
                self.status.error_message = "Camera opened but cannot read frame"
                logger.error(self.status.error_message)
                return False
            
            self.status.connected = True
            self.status.error_message = None
            logger.info(f"Camera {self.config.camera_id} connected successfully")
            
            return True
            
        except Exception as e:
            self.status.connected = False
            self.status.error_message = str(e)
            logger.error(f"Failed to connect camera {self.config.camera_id}: {e}")
            return False
    
    def _configure_camera(self) -> None:
        """
        Configure camera settings (resolution, fps, exposure, etc.)
        """
        if self.cap is None:
            return
        
        try:
            # Set resolution
            width, height = self.config.resolution
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            
            # Set FPS
            self.cap.set(cv2.CAP_PROP_FPS, self.config.fps)
            
            # Set exposure (if not auto)
            if self.config.exposure >= 0:
                self.cap.set(cv2.CAP_PROP_EXPOSURE, self.config.exposure)
            
            # Set gain
            self.cap.set(cv2.CAP_PROP_GAIN, self.config.gain)
            
            # Set autofocus
            if self.config.auto_focus:
                self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)
            else:
                self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
            
            logger.debug(f"Camera {self.config.camera_id} configured: "
                        f"{width}x{height} @ {self.config.fps}fps")
            
        except Exception as e:
            logger.warning(f"Failed to configure camera {self.config.camera_id}: {e}")
    
    def capture(self) -> CaptureResult:
        """
        Chụp một frame từ camera
        
        Returns:
            CaptureResult object
            
        Performance: < 50ms
        """
        start_time = time.time()
        
        if not self.status.connected or self.cap is None:
            return CaptureResult(
                success=False,
                camera_id=self.config.camera_id,
                error_message="Camera not connected"
            )
        
        try:
            # Capture frame
            ret, frame = self.cap.read()
            
            if not ret or frame is None:
                return CaptureResult(
                    success=False,
                    camera_id=self.config.camera_id,
                    error_message="Failed to read frame"
                )
            
            # Validate frame
            if frame.size == 0:
                return CaptureResult(
                    success=False,
                    camera_id=self.config.camera_id,
                    error_message="Empty frame"
                )
            
            # Update status
            capture_time = time.time() - start_time
            self.status.last_capture_time = datetime.now()
            self.status.frame_count += 1
            
            return CaptureResult(
                success=True,
                image=frame,
                timestamp=self.status.last_capture_time,
                camera_id=self.config.camera_id,
                capture_time_ms=capture_time * 1000
            )
            
        except Exception as e:
            logger.error(f"Capture failed for camera {self.config.camera_id}: {e}")
            return CaptureResult(
                success=False,
                camera_id=self.config.camera_id,
                error_message=str(e)
            )
    
    def preprocess(self, image: np.ndarray) -> np.ndarray:
        """
        Tiền xử lý image trước khi đưa vào OCR/Pattern Matching
        
        Steps:
        1. Convert to grayscale (nếu cần cho OCR)
        2. Noise reduction (Gaussian blur)
        3. Contrast enhancement (CLAHE)
        
        Args:
            image: Raw image từ camera (BGR format)
            
        Returns:
            Preprocessed image
            
        Performance: < 50ms
        """
        try:
            start_time = time.time()
            
            # Convert to grayscale for OCR processing
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image
            
            # 1. Noise reduction với Gaussian blur
            # Kernel size 5x5 là balance tốt giữa noise reduction và detail preservation
            denoised = cv2.GaussianBlur(gray, (5, 5), 0)
            
            # 2. Contrast enhancement với CLAHE
            # (Contrast Limited Adaptive Histogram Equalization)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(denoised)
            
            # Convert back to BGR for consistency
            result = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)
            
            elapsed = time.time() - start_time
            logger.debug(f"Preprocessing completed in {elapsed*1000:.2f}ms")
            
            return result
            
        except Exception as e:
            logger.error(f"Preprocessing failed: {e}")
            # Return original image nếu preprocessing fails
            return image
    
    def disconnect(self) -> None:
        """
        Ngắt kết nối camera và giải phóng resources
        """
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        
        self.status.connected = False
        logger.info(f"Camera {self.config.camera_id} disconnected")
    
    def reconnect(self) -> bool:
        """
        Thử reconnect camera
        
        Returns:
            True nếu reconnect thành công
        """
        logger.info(f"Attempting to reconnect camera {self.config.camera_id}...")
        self.disconnect()
        time.sleep(0.5)  # Wait before reconnecting
        return self.connect()
    
    def get_status(self) -> CameraStatus:
        """
        Lấy trạng thái hiện tại của camera
        
        Returns:
            CameraStatus object
        """
        return self.status


class DualCameraHandler:
    """
    Handler cho 2 cameras (Upper & Lower)
    
    Quản lý sequential capture và preprocessing cho cả 2 cameras.
    """
    
    def __init__(
        self,
        upper_config: CameraConfig,
        lower_config: CameraConfig
    ):
        """
        Khởi tạo dual camera handler
        
        Args:
            upper_config: Config cho upper camera
            lower_config: Config cho lower camera
        """
        self.upper_camera = CameraHandler(upper_config)
        self.lower_camera = CameraHandler(lower_config)
        
        logger.info("Dual camera handler initialized")
    
    def connect_all(self) -> Tuple[bool, bool]:
        """
        Kết nối cả 2 cameras
        
        Returns:
            (upper_connected, lower_connected) tuple
        """
        upper_ok = self.upper_camera.connect()
        lower_ok = self.lower_camera.connect()
        
        return upper_ok, lower_ok
    
    def capture_dual_sequential(
        self,
        preprocess: bool = True,
        save_raw: bool = False,
        save_dir: Optional[str] = None
    ) -> DualCaptureResult:
        """
        Chụp ảnh từ cả 2 cameras theo trình tự Sequential
        
        Workflow:
        1. Capture Upper camera trước
        2. Ngay sau đó capture Lower camera
        3. Preprocess cả 2 images (nếu enabled)
        4. Synchronize timestamps
        5. Optionally save raw images
        
        Args:
            preprocess: Enable preprocessing
            save_raw: Save raw images to disk
            save_dir: Directory để save images
            
        Returns:
            DualCaptureResult object
            
        Performance target: < 200ms total
        """
        start_time = time.time()
        
        # Step 1: Capture Upper camera
        logger.debug("Capturing upper camera...")
        upper_result = self.upper_camera.capture()
        
        if not upper_result.success:
            logger.error(f"Upper camera capture failed: {upper_result.error_message}")
            return DualCaptureResult(
                success=False,
                upper_result=upper_result,
                total_time_ms=(time.time() - start_time) * 1000
            )
        
        # Step 2: Capture Lower camera (ngay sau Upper)
        logger.debug("Capturing lower camera...")
        lower_result = self.lower_camera.capture()
        
        if not lower_result.success:
            logger.error(f"Lower camera capture failed: {lower_result.error_message}")
            return DualCaptureResult(
                success=False,
                upper_result=upper_result,
                lower_result=lower_result,
                total_time_ms=(time.time() - start_time) * 1000
            )
        
        # Step 3: Preprocess images (nếu enabled)
        if preprocess:
            logger.debug("Preprocessing images...")
            upper_result.image = self.upper_camera.preprocess(upper_result.image)
            lower_result.image = self.lower_camera.preprocess(lower_result.image)
        
        # Step 4: Check timestamp synchronization
        # Timestamps should be very close (< 100ms difference)
        time_diff = abs(
            (upper_result.timestamp - lower_result.timestamp).total_seconds()
        )
        synchronized = time_diff < 0.1  # 100ms threshold
        
        if not synchronized:
            logger.warning(
                f"Timestamps not synchronized: {time_diff*1000:.2f}ms difference"
            )
        
        # Step 5: Save raw images (optional)
        if save_raw and save_dir:
            self._save_images(upper_result, lower_result, save_dir)
        
        # Calculate total time
        total_time = (time.time() - start_time) * 1000
        
        # Log performance
        logger.info(
            f"Dual capture completed: "
            f"Upper={upper_result.capture_time_ms:.2f}ms, "
            f"Lower={lower_result.capture_time_ms:.2f}ms, "
            f"Total={total_time:.2f}ms"
        )
        
        # Check performance target
        if total_time > 200:
            logger.warning(
                f"Performance target exceeded: {total_time:.2f}ms > 200ms"
            )
        
        return DualCaptureResult(
            success=True,
            upper_result=upper_result,
            lower_result=lower_result,
            total_time_ms=total_time,
            synchronized=synchronized
        )
    
    def _save_images(
        self,
        upper_result: CaptureResult,
        lower_result: CaptureResult,
        save_dir: str
    ) -> None:
        """
        Save captured images to disk
        
        Args:
            upper_result: Upper camera result
            lower_result: Lower camera result
            save_dir: Directory to save images
        """
        try:
            save_path = Path(save_dir)
            save_path.mkdir(parents=True, exist_ok=True)
            
            # Generate filenames với timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            
            upper_filename = save_path / f"upper_{timestamp}.jpg"
            lower_filename = save_path / f"lower_{timestamp}.jpg"
            
            # Save images
            cv2.imwrite(str(upper_filename), upper_result.image)
            cv2.imwrite(str(lower_filename), lower_result.image)
            
            logger.info(f"Images saved: {upper_filename}, {lower_filename}")
            
        except Exception as e:
            logger.error(f"Failed to save images: {e}")
    
    def disconnect_all(self) -> None:
        """
        Ngắt kết nối cả 2 cameras
        """
        self.upper_camera.disconnect()
        self.lower_camera.disconnect()
        logger.info("All cameras disconnected")
    
    def get_status_all(self) -> Tuple[CameraStatus, CameraStatus]:
        """
        Lấy status của cả 2 cameras
        
        Returns:
            (upper_status, lower_status) tuple
        """
        return (
            self.upper_camera.get_status(),
            self.lower_camera.get_status()
        )


# Convenience function
def create_dual_camera_handler(
    upper_camera_id: int = 0,
    lower_camera_id: int = 1,
    resolution: Tuple[int, int] = (1920, 1080)
) -> DualCameraHandler:
    """
    Tạo DualCameraHandler với default configuration
    
    Args:
        upper_camera_id: Upper camera device ID
        lower_camera_id: Lower camera device ID
        resolution: Camera resolution
        
    Returns:
        DualCameraHandler instance
    """
    upper_config = CameraConfig(
        camera_id=upper_camera_id,
        resolution=resolution
    )
    
    lower_config = CameraConfig(
        camera_id=lower_camera_id,
        resolution=resolution
    )
    
    return DualCameraHandler(upper_config, lower_config)

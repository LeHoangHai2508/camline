"""
Configuration Manager for Cam AI Dual-Camera Label Inspection System

Quản lý configuration từ JSON file:
- Load/Save configuration
- Validate configuration values
- Provide default configuration
- Support runtime updates

Configuration includes:
- System settings (database, logging, etc.)
- Camera settings (resolution, fps, exposure, gain)
- OCR engine selection (Tesseract/PaddleOCR)
- Thresholds (text similarity, pattern matching)
- Performance settings (target time, workers)
- Preprocessing settings (blur, CLAHE)
"""

import json
import logging
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, Any, List, Tuple
from enum import Enum


logger = logging.getLogger(__name__)


class OCREngine(Enum):
    """OCR Engine types"""
    TESSERACT = "tesseract"
    PADDLEOCR = "paddleocr"


@dataclass
class Resolution:
    """Camera resolution"""
    width: int = 1920
    height: int = 1080
    
    def to_dict(self) -> Dict[str, int]:
        return {"width": self.width, "height": self.height}
    
    @classmethod
    def from_dict(cls, data: Dict[str, int]) -> 'Resolution':
        return cls(width=data.get('width', 1920), height=data.get('height', 1080))


@dataclass
class CameraConfig:
    """
    Camera configuration
    
    Attributes:
        camera_id: Camera device ID
        resolution: Camera resolution
        fps: Frames per second
        exposure: Exposure value (-1 for auto)
        gain: Gain value (-1 for auto)
        auto_focus: Enable auto focus
    """
    camera_id: int = 0
    resolution: Resolution = field(default_factory=Resolution)
    fps: int = 30
    exposure: int = -1
    gain: int = -1
    auto_focus: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "camera_id": self.camera_id,
            "resolution": self.resolution.to_dict(),
            "fps": self.fps,
            "exposure": self.exposure,
            "gain": self.gain,
            "auto_focus": self.auto_focus
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CameraConfig':
        return cls(
            camera_id=data.get('camera_id', 0),
            resolution=Resolution.from_dict(data.get('resolution', {})),
            fps=data.get('fps', 30),
            exposure=data.get('exposure', -1),
            gain=data.get('gain', -1),
            auto_focus=data.get('auto_focus', True)
        )


@dataclass
class TesseractConfig:
    """Tesseract OCR configuration"""
    lang: str = "eng"
    config: str = "--psm 7 --oem 3"
    
    def to_dict(self) -> Dict[str, str]:
        return {"lang": self.lang, "config": self.config}
    
    @classmethod
    def from_dict(cls, data: Dict[str, str]) -> 'TesseractConfig':
        return cls(
            lang=data.get('lang', 'eng'),
            config=data.get('config', '--psm 7 --oem 3')
        )


@dataclass
class PaddleOCRConfig:
    """PaddleOCR configuration"""
    lang: str = "en"
    use_gpu: bool = False
    use_angle_cls: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "lang": self.lang,
            "use_gpu": self.use_gpu,
            "use_angle_cls": self.use_angle_cls
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PaddleOCRConfig':
        return cls(
            lang=data.get('lang', 'en'),
            use_gpu=data.get('use_gpu', False),
            use_angle_cls=data.get('use_angle_cls', True)
        )


@dataclass
class OCRConfig:
    """
    OCR configuration
    
    Attributes:
        engine: OCR engine to use (tesseract/paddleocr)
        tesseract: Tesseract configuration
        paddleocr: PaddleOCR configuration
    """
    engine: str = "tesseract"
    tesseract: TesseractConfig = field(default_factory=TesseractConfig)
    paddleocr: PaddleOCRConfig = field(default_factory=PaddleOCRConfig)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "engine": self.engine,
            "tesseract": self.tesseract.to_dict(),
            "paddleocr": self.paddleocr.to_dict()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'OCRConfig':
        return cls(
            engine=data.get('engine', 'tesseract'),
            tesseract=TesseractConfig.from_dict(data.get('tesseract', {})),
            paddleocr=PaddleOCRConfig.from_dict(data.get('paddleocr', {}))
        )


@dataclass
class ThresholdsConfig:
    """
    Thresholds configuration
    
    Attributes:
        text_similarity: Text similarity threshold (0.0-1.0)
        pattern_match: Pattern matching threshold (0.0-1.0)
        ocr_confidence: Minimum OCR confidence (0.0-1.0)
    """
    text_similarity: float = 0.85
    pattern_match: float = 0.85
    ocr_confidence: float = 0.6
    
    def to_dict(self) -> Dict[str, float]:
        return {
            "text_similarity": self.text_similarity,
            "pattern_match": self.pattern_match,
            "ocr_confidence": self.ocr_confidence
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, float]) -> 'ThresholdsConfig':
        return cls(
            text_similarity=data.get('text_similarity', 0.85),
            pattern_match=data.get('pattern_match', 0.85),
            ocr_confidence=data.get('ocr_confidence', 0.6)
        )


@dataclass
class PerformanceConfig:
    """
    Performance configuration
    
    Attributes:
        target_time_ms: Target processing time (ms)
        warning_time_ms: Warning threshold (ms)
        max_workers: Maximum thread pool workers
        enable_parallel_processing: Enable parallel OCR + Pattern
    """
    target_time_ms: int = 1000
    warning_time_ms: int = 800
    max_workers: int = 4
    enable_parallel_processing: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "target_time_ms": self.target_time_ms,
            "warning_time_ms": self.warning_time_ms,
            "max_workers": self.max_workers,
            "enable_parallel_processing": self.enable_parallel_processing
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PerformanceConfig':
        return cls(
            target_time_ms=data.get('target_time_ms', 1000),
            warning_time_ms=data.get('warning_time_ms', 800),
            max_workers=data.get('max_workers', 4),
            enable_parallel_processing=data.get('enable_parallel_processing', True)
        )


@dataclass
class PreprocessingConfig:
    """
    Image preprocessing configuration
    
    Attributes:
        enable_gaussian_blur: Enable Gaussian blur
        gaussian_kernel_size: Kernel size for Gaussian blur
        enable_clahe: Enable CLAHE
        clahe_clip_limit: CLAHE clip limit
        clahe_tile_grid_size: CLAHE tile grid size
    """
    enable_gaussian_blur: bool = True
    gaussian_kernel_size: Tuple[int, int] = (3, 3)
    enable_clahe: bool = True
    clahe_clip_limit: float = 2.0
    clahe_tile_grid_size: Tuple[int, int] = (8, 8)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "enable_gaussian_blur": self.enable_gaussian_blur,
            "gaussian_kernel_size": list(self.gaussian_kernel_size),
            "enable_clahe": self.enable_clahe,
            "clahe_clip_limit": self.clahe_clip_limit,
            "clahe_tile_grid_size": list(self.clahe_tile_grid_size)
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PreprocessingConfig':
        return cls(
            enable_gaussian_blur=data.get('enable_gaussian_blur', True),
            gaussian_kernel_size=tuple(data.get('gaussian_kernel_size', [3, 3])),
            enable_clahe=data.get('enable_clahe', True),
            clahe_clip_limit=data.get('clahe_clip_limit', 2.0),
            clahe_tile_grid_size=tuple(data.get('clahe_tile_grid_size', [8, 8]))
        )


@dataclass
class WindowConfig:
    """UI Window configuration"""
    title: str = "Cam AI - Dual Camera Label Inspection"
    width: int = 1600
    height: int = 900
    resizable: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "width": self.width,
            "height": self.height,
            "resizable": self.resizable
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'WindowConfig':
        return cls(
            title=data.get('title', 'Cam AI - Dual Camera Label Inspection'),
            width=data.get('width', 1600),
            height=data.get('height', 900),
            resizable=data.get('resizable', True)
        )


@dataclass
class CameraPreviewConfig:
    """Camera preview configuration"""
    width: int = 480
    height: int = 360
    update_interval_ms: int = 100
    border_width: int = 2
    border_color: str = "#2196F3"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "width": self.width,
            "height": self.height,
            "update_interval_ms": self.update_interval_ms,
            "border_width": self.border_width,
            "border_color": self.border_color
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CameraPreviewConfig':
        return cls(
            width=data.get('width', 480),
            height=data.get('height', 360),
            update_interval_ms=data.get('update_interval_ms', 100),
            border_width=data.get('border_width', 2),
            border_color=data.get('border_color', '#2196F3')
        )


@dataclass
class ColorsConfig:
    """UI Colors configuration"""
    background: str = "#F5F5F5"
    panel_background: str = "#FFFFFF"
    ok_status: str = "#4CAF50"
    ng_status: str = "#F44336"
    warning: str = "#FF9800"
    text_primary: str = "#212121"
    text_secondary: str = "#757575"
    button_primary: str = "#2196F3"
    button_hover: str = "#1976D2"
    
    def to_dict(self) -> Dict[str, str]:
        return {
            "background": self.background,
            "panel_background": self.panel_background,
            "ok_status": self.ok_status,
            "ng_status": self.ng_status,
            "warning": self.warning,
            "text_primary": self.text_primary,
            "text_secondary": self.text_secondary,
            "button_primary": self.button_primary,
            "button_hover": self.button_hover
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, str]) -> 'ColorsConfig':
        return cls(
            background=data.get('background', '#F5F5F5'),
            panel_background=data.get('panel_background', '#FFFFFF'),
            ok_status=data.get('ok_status', '#4CAF50'),
            ng_status=data.get('ng_status', '#F44336'),
            warning=data.get('warning', '#FF9800'),
            text_primary=data.get('text_primary', '#212121'),
            text_secondary=data.get('text_secondary', '#757575'),
            button_primary=data.get('button_primary', '#2196F3'),
            button_hover=data.get('button_hover', '#1976D2')
        )


@dataclass
class FontsConfig:
    """UI Fonts configuration"""
    title: List[Any] = field(default_factory=lambda: ["Arial", 24, "bold"])
    status_large: List[Any] = field(default_factory=lambda: ["Arial", 72, "bold"])
    label: List[Any] = field(default_factory=lambda: ["Arial", 12, "normal"])
    value: List[Any] = field(default_factory=lambda: ["Arial", 14, "bold"])
    button: List[Any] = field(default_factory=lambda: ["Arial", 12, "bold"])
    
    def to_dict(self) -> Dict[str, List[Any]]:
        return {
            "title": self.title,
            "status_large": self.status_large,
            "label": self.label,
            "value": self.value,
            "button": self.button
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, List[Any]]) -> 'FontsConfig':
        return cls(
            title=data.get('title', ["Arial", 24, "bold"]),
            status_large=data.get('status_large', ["Arial", 72, "bold"]),
            label=data.get('label', ["Arial", 12, "normal"]),
            value=data.get('value', ["Arial", 14, "bold"]),
            button=data.get('button', ["Arial", 12, "bold"])
        )


@dataclass
class UIConfig:
    """
    UI configuration
    
    Attributes:
        window: Window settings
        camera_preview: Camera preview settings
        colors: Color scheme
        fonts: Font settings
    """
    window: WindowConfig = field(default_factory=WindowConfig)
    camera_preview: CameraPreviewConfig = field(default_factory=CameraPreviewConfig)
    colors: ColorsConfig = field(default_factory=ColorsConfig)
    fonts: FontsConfig = field(default_factory=FontsConfig)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "window": self.window.to_dict(),
            "camera_preview": self.camera_preview.to_dict(),
            "colors": self.colors.to_dict(),
            "fonts": self.fonts.to_dict()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'UIConfig':
        return cls(
            window=WindowConfig.from_dict(data.get('window', {})),
            camera_preview=CameraPreviewConfig.from_dict(data.get('camera_preview', {})),
            colors=ColorsConfig.from_dict(data.get('colors', {})),
            fonts=FontsConfig.from_dict(data.get('fonts', {}))
        )


@dataclass
class SystemConfig:
    """
    System configuration
    
    Attributes:
        name: System name
        version: System version
        log_level: Logging level
        database_path: Database file path
        templates_dir: Templates directory
    """
    name: str = "Cam AI Dual-Camera Label Inspection System"
    version: str = "1.0.0"
    log_level: str = "INFO"
    database_path: str = "data/database/inspection.db"
    templates_dir: str = "templates"
    
    def to_dict(self) -> Dict[str, str]:
        return {
            "name": self.name,
            "version": self.version,
            "log_level": self.log_level,
            "database_path": self.database_path,
            "templates_dir": self.templates_dir
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, str]) -> 'SystemConfig':
        return cls(
            name=data.get('name', 'Cam AI Dual-Camera Label Inspection System'),
            version=data.get('version', '1.0.0'),
            log_level=data.get('log_level', 'INFO'),
            database_path=data.get('database_path', 'data/database/inspection.db'),
            templates_dir=data.get('templates_dir', 'templates')
        )


@dataclass
class AppConfig:
    """
    Complete application configuration
    
    Attributes:
        system: System settings
        cameras: Camera configurations (upper, lower)
        ocr: OCR configuration
        thresholds: Thresholds configuration
        performance: Performance settings
        preprocessing: Preprocessing settings
        ui: UI settings
    """
    system: SystemConfig = field(default_factory=SystemConfig)
    upper_camera: CameraConfig = field(default_factory=lambda: CameraConfig(camera_id=0))
    lower_camera: CameraConfig = field(default_factory=lambda: CameraConfig(camera_id=1))
    ocr: OCRConfig = field(default_factory=OCRConfig)
    thresholds: ThresholdsConfig = field(default_factory=ThresholdsConfig)
    performance: PerformanceConfig = field(default_factory=PerformanceConfig)
    preprocessing: PreprocessingConfig = field(default_factory=PreprocessingConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "system": self.system.to_dict(),
            "cameras": {
                "upper": self.upper_camera.to_dict(),
                "lower": self.lower_camera.to_dict()
            },
            "ocr": self.ocr.to_dict(),
            "thresholds": self.thresholds.to_dict(),
            "performance": self.performance.to_dict(),
            "preprocessing": self.preprocessing.to_dict(),
            "ui": self.ui.to_dict()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AppConfig':
        cameras = data.get('cameras', {})
        return cls(
            system=SystemConfig.from_dict(data.get('system', {})),
            upper_camera=CameraConfig.from_dict(cameras.get('upper', {})),
            lower_camera=CameraConfig.from_dict(cameras.get('lower', {})),
            ocr=OCRConfig.from_dict(data.get('ocr', {})),
            thresholds=ThresholdsConfig.from_dict(data.get('thresholds', {})),
            performance=PerformanceConfig.from_dict(data.get('performance', {})),
            preprocessing=PreprocessingConfig.from_dict(data.get('preprocessing', {})),
            ui=UIConfig.from_dict(data.get('ui', {}))
        )


class ConfigurationManager:
    """
    Configuration Manager
    
    Features:
    - Load configuration from JSON file
    - Save configuration to JSON file
    - Validate configuration values
    - Provide default configuration
    - Support runtime updates
    """
    
    def __init__(self, config_path: str = "config/config.json"):
        """
        Initialize configuration manager
        
        Args:
            config_path: Path to configuration file
        """
        self.config_path = Path(config_path)
        self.config: Optional[AppConfig] = None
        
        # Load configuration
        self.load_config()
        
        logger.info(f"Configuration manager initialized: {config_path}")
    
    def load_config(self) -> AppConfig:
        """
        Load configuration from file
        
        Returns:
            AppConfig object
        """
        try:
            if self.config_path.exists():
                logger.info(f"Loading configuration from {self.config_path}")
                
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                self.config = AppConfig.from_dict(data)
                
                # Validate configuration
                validation_errors = self.validate_config(self.config)
                if validation_errors:
                    logger.warning(f"Configuration validation warnings: {validation_errors}")
                
                logger.info("Configuration loaded successfully")
            else:
                logger.warning(f"Configuration file not found: {self.config_path}")
                logger.info("Using default configuration")
                self.config = self._get_default_config()
                
                # Save default configuration
                self.save_config()
            
            return self.config
            
        except Exception as e:
            logger.error(f"Failed to load configuration: {e}")
            logger.info("Using default configuration")
            self.config = self._get_default_config()
            return self.config
    
    def save_config(self, config: Optional[AppConfig] = None) -> bool:
        """
        Save configuration to file
        
        Args:
            config: Configuration to save (uses current if None)
            
        Returns:
            True if successful
        """
        try:
            if config is None:
                config = self.config
            
            if config is None:
                logger.error("No configuration to save")
                return False
            
            # Create directory if not exists
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Save to file
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config.to_dict(), f, indent=2, ensure_ascii=False)
            
            logger.info(f"Configuration saved: {self.config_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save configuration: {e}")
            return False
    
    def validate_config(self, config: AppConfig) -> List[str]:
        """
        Validate configuration values
        
        Args:
            config: Configuration to validate
            
        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []
        
        # Validate camera IDs
        if config.upper_camera.camera_id < 0:
            errors.append(f"Invalid upper camera ID: {config.upper_camera.camera_id}")
        
        if config.lower_camera.camera_id < 0:
            errors.append(f"Invalid lower camera ID: {config.lower_camera.camera_id}")
        
        # Validate resolutions
        if config.upper_camera.resolution.width <= 0 or config.upper_camera.resolution.height <= 0:
            errors.append(f"Invalid upper camera resolution: {config.upper_camera.resolution.width}x{config.upper_camera.resolution.height}")
        
        if config.lower_camera.resolution.width <= 0 or config.lower_camera.resolution.height <= 0:
            errors.append(f"Invalid lower camera resolution: {config.lower_camera.resolution.width}x{config.lower_camera.resolution.height}")
        
        # Validate FPS
        if config.upper_camera.fps <= 0:
            errors.append(f"Invalid upper camera FPS: {config.upper_camera.fps}")
        
        if config.lower_camera.fps <= 0:
            errors.append(f"Invalid lower camera FPS: {config.lower_camera.fps}")
        
        # Validate OCR engine
        valid_engines = ['tesseract', 'paddleocr']
        if config.ocr.engine not in valid_engines:
            errors.append(f"Invalid OCR engine: {config.ocr.engine}. Must be one of {valid_engines}")
        
        # Validate thresholds (0.0 - 1.0)
        if not (0.0 <= config.thresholds.text_similarity <= 1.0):
            errors.append(f"Invalid text similarity threshold: {config.thresholds.text_similarity}. Must be 0.0-1.0")
        
        if not (0.0 <= config.thresholds.pattern_match <= 1.0):
            errors.append(f"Invalid pattern match threshold: {config.thresholds.pattern_match}. Must be 0.0-1.0")
        
        if not (0.0 <= config.thresholds.ocr_confidence <= 1.0):
            errors.append(f"Invalid OCR confidence threshold: {config.thresholds.ocr_confidence}. Must be 0.0-1.0")
        
        # Validate performance settings
        if config.performance.target_time_ms <= 0:
            errors.append(f"Invalid target time: {config.performance.target_time_ms}ms")
        
        if config.performance.max_workers <= 0:
            errors.append(f"Invalid max workers: {config.performance.max_workers}")
        
        # Validate log level
        valid_log_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if config.system.log_level not in valid_log_levels:
            errors.append(f"Invalid log level: {config.system.log_level}. Must be one of {valid_log_levels}")
        
        return errors
    
    def _get_default_config(self) -> AppConfig:
        """
        Get default configuration
        
        Returns:
            Default AppConfig
        """
        return AppConfig()
    
    def update_config(self, updates: Dict[str, Any]) -> bool:
        """
        Update configuration with new values
        
        Args:
            updates: Dictionary of updates (nested keys supported)
            
        Returns:
            True if successful
            
        Example:
            manager.update_config({
                'ocr': {'engine': 'paddleocr'},
                'thresholds': {'text_similarity': 0.90}
            })
        """
        try:
            if self.config is None:
                logger.error("No configuration loaded")
                return False
            
            # Convert current config to dict
            config_dict = self.config.to_dict()
            
            # Apply updates
            self._deep_update(config_dict, updates)
            
            # Create new config from updated dict
            new_config = AppConfig.from_dict(config_dict)
            
            # Validate new configuration
            validation_errors = self.validate_config(new_config)
            if validation_errors:
                logger.error(f"Configuration validation failed: {validation_errors}")
                return False
            
            # Update current config
            self.config = new_config
            
            # Save to file
            return self.save_config()
            
        except Exception as e:
            logger.error(f"Failed to update configuration: {e}")
            return False
    
    def _deep_update(self, base: Dict[str, Any], updates: Dict[str, Any]) -> None:
        """
        Deep update dictionary
        
        Args:
            base: Base dictionary to update
            updates: Updates to apply
        """
        for key, value in updates.items():
            if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                self._deep_update(base[key], value)
            else:
                base[key] = value
    
    def get_config(self) -> AppConfig:
        """
        Get current configuration
        
        Returns:
            Current AppConfig
        """
        if self.config is None:
            self.load_config()
        return self.config
    
    def reload_config(self) -> AppConfig:
        """
        Reload configuration from file
        
        Returns:
            Reloaded AppConfig
        """
        return self.load_config()


def create_configuration_manager(config_path: str = "config/config.json") -> ConfigurationManager:
    """
    Convenience function to create ConfigurationManager
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        ConfigurationManager instance
    """
    return ConfigurationManager(config_path)

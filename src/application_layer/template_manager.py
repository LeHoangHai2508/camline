"""
Template Manager for Cam AI Dual-Camera Label Inspection System

Quản lý templates cho inspection:
- Create template từ reference images
- Extract OCR text và pattern data
- CRUD operations
- Import/Export templates

Special features:
- Auto-rotate Recto (Side 1) 180 degrees
- Extract washing symbols for pattern matching
- ROI-based text extraction
"""

import cv2
import numpy as np
import json
import logging
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime
import pytesseract

from ..data_layer.database_manager import DatabaseManager
from .configuration_manager import ConfigurationManager


logger = logging.getLogger(__name__)


@dataclass
class ROI:
    """
    Region of Interest
    
    Attributes:
        x: X coordinate (top-left)
        y: Y coordinate (top-left)
        width: Width of ROI
        height: Height of ROI
    """
    x: int
    y: int
    width: int
    height: int
    
    def to_dict(self) -> Dict[str, int]:
        """Convert to dictionary"""
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}
    
    @classmethod
    def from_dict(cls, data: Dict[str, int]) -> 'ROI':
        """Create from dictionary"""
        return cls(x=data['x'], y=data['y'], width=data['width'], height=data['height'])


@dataclass
class Template:
    """
    Template configuration
    
    Attributes:
        template_id: Unique ID (from database)
        template_name: Template name
        recto_image_path: Path to Recto (Side 1) image
        verso_image_path: Path to Verso (Side 2) image
        recto_expected_text: Expected text from Recto
        verso_expected_text: Expected text from Verso
        recto_ocr_roi: ROI for OCR on Recto (optional)
        verso_ocr_roi: ROI for OCR on Verso (optional)
        washing_symbols_path: Path to washing symbols image (for pattern matching)
        text_threshold: Similarity threshold for text matching
        match_threshold: Threshold for pattern matching
        created_at: Creation timestamp
        updated_at: Update timestamp
        active: Is template active
    """
    template_name: str
    recto_image_path: str
    verso_image_path: str
    recto_expected_text: str = ""
    verso_expected_text: str = ""
    recto_ocr_roi: Optional[ROI] = None
    verso_ocr_roi: Optional[ROI] = None
    washing_symbols_path: Optional[str] = None
    text_threshold: float = 0.85
    match_threshold: float = 0.85
    template_id: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    active: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        data = asdict(self)
        # Convert ROI objects to dicts
        if self.recto_ocr_roi:
            data['recto_ocr_roi'] = self.recto_ocr_roi.to_dict()
        if self.verso_ocr_roi:
            data['verso_ocr_roi'] = self.verso_ocr_roi.to_dict()
        # Convert datetime to string
        if self.created_at:
            data['created_at'] = self.created_at.isoformat()
        if self.updated_at:
            data['updated_at'] = self.updated_at.isoformat()
        return data
    
    @classmethod
    def from_db_row(cls, row) -> 'Template':
        """Create Template from database row"""
        # Parse JSON ROIs
        recto_roi = None
        if row['upper_ocr_roi']:
            recto_roi = ROI.from_dict(json.loads(row['upper_ocr_roi']))
        
        verso_roi = None
        if row['lower_ocr_roi']:
            verso_roi = ROI.from_dict(json.loads(row['lower_ocr_roi']))
        
        return cls(
            template_id=row['template_id'],
            template_name=row['template_name'],
            recto_image_path=row['upper_image_path'],
            verso_image_path=row['lower_image_path'],
            recto_expected_text=row['upper_expected_text'] or "",
            verso_expected_text=row['lower_expected_text'] or "",
            recto_ocr_roi=recto_roi,
            verso_ocr_roi=verso_roi,
            text_threshold=row['text_threshold'],
            match_threshold=row['match_threshold'],
            created_at=datetime.fromisoformat(row['created_at']) if row['created_at'] else None,
            updated_at=datetime.fromisoformat(row['updated_at']) if row['updated_at'] else None,
            active=bool(row['active'])
        )


class TemplateManager:
    """
    Manager cho templates
    
    Features:
    - Create template từ single image với 2 ROIs
    - Auto-rotate Recto 180 degrees
    - Extract OCR text
    - Extract washing symbols
    - CRUD operations
    - Import/Export
    """
    
    def __init__(self, db: DatabaseManager, templates_dir: str = "templates", config_manager: Optional[ConfigurationManager] = None):
        """
        Initialize template manager
        
        Args:
            db: DatabaseManager instance
            templates_dir: Directory to store template images
            config_manager: ConfigurationManager instance for OCR configuration
        """
        self.db = db
        self.templates_dir = Path(templates_dir)
        self.config_manager = config_manager
        
        # Create directories
        self.recto_dir = self.templates_dir / "recto"
        self.verso_dir = self.templates_dir / "verso"
        self.symbols_dir = self.templates_dir / "symbols"
        
        for dir_path in [self.recto_dir, self.verso_dir, self.symbols_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Template manager initialized: {templates_dir}")
    
    def _select_ocr_engine(self):
        """
        Select appropriate OCR engine based on configured languages
        
        Returns:
            OCREngine instance (TesseractOCR or HybridOCR with EasyOCR)
        """
        from ..processing_layer.ocr_engines import TesseractOCR, HybridOCR
        
        # Default to Tesseract if no config
        if not self.config_manager:
            return TesseractOCR()
        
        # Get language configuration
        lang = self.config_manager.config.ocr.tesseract.lang
        config = self.config_manager.config.ocr.tesseract.config
        
        # Check if CJK languages are present
        cjk_codes = ['chi_sim', 'chi_tra', 'jpn', 'kor', 'rus', 'ell']
        has_cjk = any(code in lang for code in cjk_codes)
        
        if has_cjk:
            # Use HybridOCR (EasyOCR + Tesseract fallback) for CJK languages
            # This now includes Double-Pass OCR for Chinese + Russian
            try:
                logger.info(f"Using HybridOCR with Double-Pass for multilingual text (lang={lang})")
                return HybridOCR(lang=lang, use_gpu=False)
            except Exception as e:
                logger.warning(f"HybridOCR initialization failed, falling back to Tesseract: {e}")
                return TesseractOCR(lang=lang, config=config)
        else:
            # Use Tesseract for non-CJK languages
            logger.info(f"Using Tesseract (lang={lang}, config={config})")
            return TesseractOCR(lang=lang, config=config)
    
    def create_from_image(
        self,
        template_name: str,
        source_image_path: str,
        recto_roi: ROI,
        verso_roi: ROI,
        washing_symbols_roi: Optional[ROI] = None,
        auto_rotate_recto: bool = True
    ) -> int:
        """
        Tạo template từ một ảnh lớn chứa cả 2 mặt
        
        Workflow:
        1. Load source image
        2. Crop Recto (Side 1) theo ROI
        3. Auto-rotate Recto 180 degrees (nếu enabled)
        4. Crop Verso (Side 2) theo ROI
        5. Extract OCR text từ cả 2 mặt
        6. Extract washing symbols (nếu có ROI)
        7. Save images
        8. Insert vào database
        
        Args:
            template_name: Tên template
            source_image_path: Path đến ảnh nguồn (chứa cả 2 mặt)
            recto_roi: ROI cho Recto (Side 1)
            verso_roi: ROI cho Verso (Side 2)
            washing_symbols_roi: ROI cho biểu tượng giặt là (optional)
            auto_rotate_recto: Tự động xoay Recto 180 độ
            
        Returns:
            template_id của template mới tạo
            
        Example:
            # Ảnh có 2 mặt cạnh nhau
            recto_roi = ROI(x=0, y=0, width=500, height=1000)
            verso_roi = ROI(x=500, y=0, width=500, height=1000)
            washing_roi = ROI(x=50, y=600, width=200, height=150)
            
            template_id = manager.create_from_image(
                "Decathlon_Label",
                "label_scan.jpg",
                recto_roi,
                verso_roi,
                washing_roi
            )
        """
        logger.info(f"Creating template '{template_name}' from {source_image_path}")
        
        try:
            # Step 1: Load source image
            source_image = cv2.imread(source_image_path)
            if source_image is None:
                raise ValueError(f"Cannot load image: {source_image_path}")
            
            logger.info(f"Source image loaded: {source_image.shape}")
            
            # Step 2: Crop Recto
            recto_image = self._crop_roi(source_image, recto_roi)
            logger.info(f"Recto cropped: {recto_image.shape}")
            
            # Step 3: Auto-rotate Recto 180 degrees
            if auto_rotate_recto:
                recto_image = cv2.rotate(recto_image, cv2.ROTATE_180)
                logger.info("Recto rotated 180 degrees")
            
            # Step 4: Crop Verso
            verso_image = self._crop_roi(source_image, verso_roi)
            logger.info(f"Verso cropped: {verso_image.shape}")
            
            # Step 5: Extract OCR text
            logger.info("Extracting OCR text...")
            recto_result = self._extract_text_ocr(recto_image, side="RECTO")
            verso_result = self._extract_text_ocr(verso_image, side="VERSO")
            
            # Extract text strings for database storage
            recto_text = recto_result.full_text if recto_result.success else ""
            verso_text = verso_result.full_text if verso_result.success else ""
            
            logger.info(f"Recto text extracted: {len(recto_text)} chars")
            logger.info(f"Verso text extracted: {len(verso_text)} chars")
            
            # Step 6: Extract washing symbols (optional)
            washing_symbols_path = None
            if washing_symbols_roi:
                washing_symbols = self._crop_roi(source_image, washing_symbols_roi)
                
                # Rotate washing symbols if they're on Recto
                if auto_rotate_recto and self._roi_overlaps(recto_roi, washing_symbols_roi):
                    washing_symbols = cv2.rotate(washing_symbols, cv2.ROTATE_180)
                
                washing_symbols_path = self._save_washing_symbols(
                    template_name,
                    washing_symbols
                )
                logger.info(f"Washing symbols saved: {washing_symbols_path}")
            
            # Step 7: Save images
            recto_path = self._save_template_image(
                template_name,
                "recto",
                recto_image
            )
            verso_path = self._save_template_image(
                template_name,
                "verso",
                verso_image
            )
            
            logger.info(f"Images saved: {recto_path}, {verso_path}")
            
            # Step 8: Insert vào database
            template_id = self._insert_to_database(
                template_name,
                recto_path,
                verso_path,
                recto_text,
                verso_text,
                washing_symbols_path
            )
            
            logger.info(f"Template created successfully: ID={template_id}")
            
            return template_id
            
        except Exception as e:
            logger.error(f"Failed to create template: {e}")
            raise
    
    def _crop_roi(self, image: np.ndarray, roi: ROI) -> np.ndarray:
        """
        Crop image theo ROI
        
        Args:
            image: Source image
            roi: ROI to crop
            
        Returns:
            Cropped image
        """
        return image[roi.y:roi.y+roi.height, roi.x:roi.x+roi.width]
    
    def _roi_overlaps(self, roi1: ROI, roi2: ROI) -> bool:
        """
        Check if 2 ROIs overlap
        
        Args:
            roi1: First ROI
            roi2: Second ROI
            
        Returns:
            True if overlapping
        """
        return not (
            roi1.x + roi1.width < roi2.x or
            roi2.x + roi2.width < roi1.x or
            roi1.y + roi1.height < roi2.y or
            roi2.y + roi2.height < roi1.y
        )
    
    def _extract_text_ocr(self, image: np.ndarray, side: str = "UNKNOWN"):
        """
        Extract text from image using appropriate OCR engine
        
        FAST-TRACK IMPLEMENTATION: Returns full OCRResult object instead of string
        PERFORMANCE OPTIMIZATION: Accepts side parameter for intelligent routing
        
        Args:
            image: Input image
            side: Side identifier ("RECTO", "VERSO", or "UNKNOWN") for performance routing
            
        Returns:
            OCRResult object with full metadata (text, timing, preprocessing info)
        """
        try:
            # Log original image size
            original_shape = image.shape
            logger.info(f"[OCR] Original image size: {original_shape[1]}x{original_shape[0]}")
            logger.info(f"[OCR] Side: {side}")
            
            # Select appropriate OCR engine
            engine = self._select_ocr_engine()
            
            # Extract text using selected engine (without side parameter - not supported)
            result = engine.extract_text(image)
            
            if result.success:
                # Log extraction results
                logger.info(f"[OCR] Extracted text length: {len(result.full_text)} characters")
                logger.info(f"[OCR] Processing time: {result.processing_time:.3f}s")
                if result.language_detected:
                    logger.info(f"[OCR] Language detected: {result.language_detected}")
                
                # FAST-TRACK: Return full OCRResult object
                return result
            else:
                logger.error(f"OCR extraction failed: {result.error_message}")
                # Return empty OCRResult on failure
                from ..processing_layer.ocr_engines import OCRResult
                return OCRResult(
                    full_text="",
                    success=False,
                    error_message=result.error_message,
                    processing_time=result.processing_time
                )
                
        except Exception as e:
            logger.error(f"OCR extraction failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # Return empty OCRResult on exception
            from ..processing_layer.ocr_engines import OCRResult
            return OCRResult(
                full_text="",
                success=False,
                error_message=str(e),
                processing_time=0.0
            )
    
    def _save_template_image(
        self,
        template_name: str,
        side: str,
        image: np.ndarray
    ) -> str:
        """
        Save template image
        
        Args:
            template_name: Template name
            side: "recto" or "verso"
            image: Image to save
            
        Returns:
            Relative path to saved image
        """
        # Sanitize template name for filename
        safe_name = template_name.replace(" ", "_").replace("/", "_")
        
        # Generate filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{safe_name}_{timestamp}.jpg"
        
        # Determine directory
        if side == "recto":
            save_dir = self.recto_dir
        else:
            save_dir = self.verso_dir
        
        # Save image
        filepath = save_dir / filename
        cv2.imwrite(str(filepath), image)
        
        # Return relative path
        return str(filepath.relative_to(Path.cwd()))
    
    def _save_washing_symbols(
        self,
        template_name: str,
        symbols_image: np.ndarray
    ) -> str:
        """
        Save washing symbols image
        
        Args:
            template_name: Template name
            symbols_image: Symbols image
            
        Returns:
            Relative path to saved image
        """
        safe_name = template_name.replace(" ", "_").replace("/", "_")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{safe_name}_symbols_{timestamp}.jpg"
        
        filepath = self.symbols_dir / filename
        cv2.imwrite(str(filepath), symbols_image)
        
        return str(filepath.relative_to(Path.cwd()))
    
    def _insert_to_database(
        self,
        template_name: str,
        recto_path: str,
        verso_path: str,
        recto_text: str,
        verso_text: str,
        washing_symbols_path: Optional[str] = None
    ) -> int:
        """
        Insert template vào database
        
        Args:
            template_name: Template name
            recto_path: Path to Recto image
            verso_path: Path to Verso image
            recto_text: Expected text from Recto
            verso_text: Expected text from Verso
            washing_symbols_path: Path to washing symbols (optional)
            
        Returns:
            template_id
        """
        query = """
            INSERT INTO templates (
                template_name, upper_image_path, lower_image_path,
                upper_expected_text, lower_expected_text,
                text_threshold, match_threshold
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        
        params = (
            template_name,
            recto_path,  # Upper = Recto
            verso_path,  # Lower = Verso
            recto_text,
            verso_text,
            0.85,  # Default text threshold
            0.85   # Default match threshold
        )
        
        template_id = self.db.execute_insert(query, params)
        
        # Store washing symbols path in metadata if provided
        if washing_symbols_path:
            self.db.execute_insert(
                "INSERT INTO system_metadata (key, value) VALUES (?, ?)",
                (f"template_{template_id}_washing_symbols", washing_symbols_path)
            )
        
        return template_id
    
    def get_template(self, template_id: int) -> Optional[Template]:
        """
        Lấy template theo ID
        
        Args:
            template_id: Template ID
            
        Returns:
            Template object hoặc None
        """
        row = self.db.execute_query(
            "SELECT * FROM templates WHERE template_id = ?",
            (template_id,),
            fetch_one=True
        )
        
        if row:
            return Template.from_db_row(row)
        return None
    
    def list_templates(self, active_only: bool = True) -> List[Template]:
        """
        List tất cả templates
        
        Args:
            active_only: Chỉ lấy active templates
            
        Returns:
            List of Template objects
        """
        if active_only:
            query = "SELECT * FROM templates WHERE active = 1 ORDER BY created_at DESC"
        else:
            query = "SELECT * FROM templates ORDER BY created_at DESC"
        
        rows = self.db.execute_query(query)
        
        return [Template.from_db_row(row) for row in rows]
    
    def delete_template(self, template_id: int) -> bool:
        """
        Xóa template (soft delete - set active = 0)
        
        Args:
            template_id: Template ID
            
        Returns:
            True nếu thành công
        """
        count = self.db.execute_update(
            "UPDATE templates SET active = 0, updated_at = CURRENT_TIMESTAMP WHERE template_id = ?",
            (template_id,)
        )
        
        return count > 0
    
    def export_template(self, template_id: int, export_path: str) -> bool:
        """
        Export template ra JSON file
        
        Args:
            template_id: Template ID
            export_path: Path to export file
            
        Returns:
            True nếu thành công
        """
        template = self.get_template(template_id)
        if not template:
            return False
        
        try:
            with open(export_path, 'w', encoding='utf-8') as f:
                json.dump(template.to_dict(), f, indent=2, ensure_ascii=False)
            
            logger.info(f"Template exported: {export_path}")
            return True
            
        except Exception as e:
            logger.error(f"Export failed: {e}")
            return False


def create_template_manager(
    db_path: str = "data/database/inspection.db",
    templates_dir: str = "templates",
    config_path: str = "config/config.json"
) -> TemplateManager:
    """
    Convenience function to create TemplateManager with configuration
    
    Args:
        db_path: Database path
        templates_dir: Templates directory
        config_path: Configuration file path
        
    Returns:
        TemplateManager instance
    """
    db = DatabaseManager(db_path)
    config_manager = ConfigurationManager(config_path)
    return TemplateManager(db, templates_dir, config_manager)

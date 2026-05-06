"""
Inspection Controller for Cam AI Dual-Camera Label Inspection System

Orchestrates toàn bộ inspection workflow:
1. Capture images từ 2 cameras (Sequential: Upper → Lower)
2. Extract OCR text từ cả 2 images
3. Compare với template
4. Apply dual-result logic (AND)
5. Save scan log to database

Performance target: < 1000ms end-to-end
"""

import time
import logging
from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..processing_layer.camera_handler import DualCameraHandler, CaptureResult
from ..processing_layer.ocr_engines import TesseractOCR, OCRResult
from ..processing_layer.pattern_matcher import PatternMatcher, MatchResult
from ..application_layer.template_manager import TemplateManager, Template
from ..data_layer.database_manager import DatabaseManager


logger = logging.getLogger(__name__)


@dataclass
class CameraSideResult:
    """
    Kết quả inspection từ một camera side
    
    Attributes:
        camera_name: "upper" or "lower"
        ocr_text: Text extracted từ OCR
        text_similarity: Similarity score với template text
        pattern_score: Pattern matching score
        ocr_ok: OCR có pass threshold không
        pattern_ok: Pattern có pass threshold không
        overall_ok: Kết quả tổng thể (OK/NG)
        capture_time_ms: Thời gian capture
        ocr_time_ms: Thời gian OCR
        pattern_time_ms: Thời gian pattern matching
        success: Processing có thành công không
        error_message: Error message nếu có
    """
    camera_name: str
    ocr_text: str = ""
    text_similarity: float = 0.0
    pattern_score: float = 0.0
    ocr_ok: bool = False
    pattern_ok: bool = False
    overall_ok: bool = False
    capture_time_ms: float = 0.0
    ocr_time_ms: float = 0.0
    pattern_time_ms: float = 0.0
    success: bool = True
    error_message: Optional[str] = None


@dataclass
class InspectionResult:
    """
    Kết quả inspection cuối cùng
    
    Attributes:
        final_result: "OK" or "NG"
        upper_result: Kết quả từ upper camera
        lower_result: Kết quả từ lower camera
        processing_time_ms: Tổng thời gian xử lý
        failure_reasons: Lý do fail (nếu NG)
        template_id: ID của template được sử dụng
        timestamp: Thời điểm inspection
        success: Inspection có thành công không
        error_message: Error message nếu có
    """
    final_result: str  # "OK" or "NG"
    upper_result: Optional[CameraSideResult] = None
    lower_result: Optional[CameraSideResult] = None
    processing_time_ms: float = 0.0
    failure_reasons: List[str] = field(default_factory=list)
    template_id: Optional[int] = None
    timestamp: datetime = field(default_factory=datetime.now)
    success: bool = True
    error_message: Optional[str] = None


class InspectionController:
    """
    Controller chính điều phối inspection workflow
    
    Orchestrates:
    - Dual camera capture (Sequential: Upper → Lower)
    - OCR text extraction
    - Template comparison
    - Dual-result logic (AND)
    - Database logging
    
    Performance: < 1000ms end-to-end
    """
    
    def __init__(
        self,
        dual_camera: DualCameraHandler,
        template_manager: TemplateManager,
        db: DatabaseManager
    ):
        """
        Initialize inspection controller
        
        Args:
            dual_camera: DualCameraHandler instance
            template_manager: TemplateManager instance
            db: DatabaseManager instance
        """
        self.dual_camera = dual_camera
        self.template_manager = template_manager
        self.db = db
        
        # Initialize OCR engine with optimized Tesseract config
        # Using PSM 7 (single line) for faster processing
        self.ocr_engine = TesseractOCR(lang='eng', config='--psm 7 --oem 3')
        
        # Initialize Pattern Matcher
        self.pattern_matcher = PatternMatcher()
        
        # Thread pool for parallel processing (OCR + Pattern matching)
        self.executor = ThreadPoolExecutor(max_workers=4)
        
        logger.info("InspectionController initialized with Optimized TesseractOCR and Pattern Matcher")
    
    def start_inspection(self, template_id: int) -> InspectionResult:
        """
        Thực hiện một inspection cycle
        
        Workflow:
        1. Load template từ database
        2. Sequential capture: Upper → Lower (với preprocessing)
        3. Extract OCR text từ cả 2 images
        4. Compare với template text
        5. Apply dual-result logic (AND)
        6. Save scan log to database
        7. Return result
        
        Args:
            template_id: ID của template để so sánh
            
        Returns:
            InspectionResult object
            
        Performance: < 1000ms end-to-end
        """
        start_time = time.time()
        
        logger.info(f"Starting inspection with template ID: {template_id}")
        
        try:
            # Step 1: Load template
            template = self.template_manager.get_template(template_id)
            if not template:
                return InspectionResult(
                    final_result="NG",
                    success=False,
                    error_message=f"Template {template_id} not found",
                    processing_time_ms=(time.time() - start_time) * 1000
                )
            
            logger.info(f"Template loaded: {template.template_name}")
            
            # Step 2: Sequential capture (Upper → Lower)
            logger.info("Capturing images (Sequential: Upper → Lower)...")
            capture_result = self.dual_camera.capture_dual_sequential(
                preprocess=True,  # Enable preprocessing for better OCR
                save_raw=False
            )
            
            if not capture_result.success:
                return InspectionResult(
                    final_result="NG",
                    success=False,
                    error_message="Camera capture failed",
                    processing_time_ms=(time.time() - start_time) * 1000
                )
            
            logger.info(
                f"Capture completed: {capture_result.total_time_ms:.2f}ms"
            )
            
            # Step 3 & 4: Process Upper camera
            logger.info("Processing Upper camera...")
            upper_result = self._process_camera_side(
                "upper",
                capture_result.upper_result,
                template.recto_expected_text,
                template.text_threshold
            )
            
            # Step 3 & 4: Process Lower camera
            logger.info("Processing Lower camera...")
            lower_result = self._process_camera_side(
                "lower",
                capture_result.lower_result,
                template.verso_expected_text,
                template.text_threshold
            )
            
            # Step 5: Apply dual-result logic (AND)
            logger.info("Applying dual-result logic...")
            final_result = self._apply_dual_logic(upper_result, lower_result)
            
            # Calculate total time
            processing_time = (time.time() - start_time) * 1000
            
            # Create inspection result
            inspection_result = InspectionResult(
                final_result=final_result,
                upper_result=upper_result,
                lower_result=lower_result,
                processing_time_ms=processing_time,
                failure_reasons=self._get_failure_reasons(
                    upper_result, lower_result
                ),
                template_id=template_id,
                timestamp=datetime.now(),
                success=True
            )
            
            # Step 6: Save scan log
            logger.info("Saving scan log...")
            self._save_scan_log(inspection_result)
            
            # Performance check
            if processing_time > 1000:
                logger.warning(
                    f"Performance target exceeded: {processing_time:.2f}ms > 1000ms"
                )
            else:
                logger.info(
                    f"✅ Inspection completed: {final_result} "
                    f"({processing_time:.2f}ms < 1000ms)"
                )
            
            return inspection_result
            
        except Exception as e:
            logger.error(f"Inspection failed: {e}")
            return InspectionResult(
                final_result="NG",
                success=False,
                error_message=str(e),
                processing_time_ms=(time.time() - start_time) * 1000
            )
    
    def _process_camera_side(
        self,
        camera_name: str,
        capture_result: CaptureResult,
        expected_text: str,
        text_threshold: float,
        template_image: Optional[object] = None,
        pattern_threshold: float = 0.85
    ) -> CameraSideResult:
        """
        Process một camera side: OCR extraction và pattern matching (parallel)
        
        Task 8.3: Parallel execution của OCR và pattern matching
        Target: < 750ms processing time
        
        Args:
            camera_name: "upper" or "lower"
            capture_result: CaptureResult từ camera
            expected_text: Expected text từ template
            text_threshold: Similarity threshold cho OCR
            template_image: Template image cho pattern matching (optional)
            pattern_threshold: Similarity threshold cho pattern matching
            
        Returns:
            CameraSideResult object
        """
        if not capture_result.success or capture_result.image is None:
            return CameraSideResult(
                camera_name=camera_name,
                success=False,
                error_message=capture_result.error_message
            )
        
        try:
            # Parallel execution của OCR và Pattern matching
            ocr_result = None
            pattern_result = None
            
            # Submit tasks to thread pool
            futures = {}
            
            # Task 1: OCR extraction
            ocr_future = self.executor.submit(
                self._run_ocr,
                capture_result.image
            )
            futures['ocr'] = ocr_future
            
            # Task 2: Pattern matching (if template image provided)
            if template_image is not None:
                pattern_future = self.executor.submit(
                    self._run_pattern_matching,
                    capture_result.image,
                    template_image,
                    pattern_threshold
                )
                futures['pattern'] = pattern_future
            
            # Wait for all tasks to complete
            for task_name, future in futures.items():
                try:
                    if task_name == 'ocr':
                        ocr_result = future.result(timeout=1.0)  # 1 second timeout
                    elif task_name == 'pattern':
                        pattern_result = future.result(timeout=1.0)
                except Exception as e:
                    logger.error(f"{camera_name} {task_name} failed: {e}")
            
            # Process OCR result
            ocr_text = ""
            text_similarity = 0.0
            ocr_time_ms = 0.0
            ocr_ok = False
            
            if ocr_result and ocr_result.success:
                ocr_text = ocr_result.full_text
                ocr_time_ms = ocr_result.processing_time * 1000
                
                # Calculate similarity
                text_similarity = self.ocr_engine.calculate_similarity(
                    ocr_text, expected_text
                )
                ocr_ok = text_similarity >= text_threshold
                
                logger.debug(
                    f"{camera_name.capitalize()} OCR: "
                    f"{len(ocr_text)} chars in {ocr_time_ms:.2f}ms, "
                    f"similarity={text_similarity:.2f}"
                )
            else:
                logger.warning(f"{camera_name} OCR failed")
            
            # Process Pattern matching result
            pattern_score = 0.0
            pattern_time_ms = 0.0
            pattern_ok = True  # Default to True if no pattern matching
            
            if pattern_result:
                pattern_score = pattern_result.score
                pattern_time_ms = pattern_result.processing_time * 1000
                pattern_ok = pattern_result.matched
                
                logger.debug(
                    f"{camera_name.capitalize()} Pattern: "
                    f"score={pattern_score:.2f} in {pattern_time_ms:.2f}ms"
                )
            
            # Determine overall OK/NG (both OCR and Pattern must pass)
            overall_ok = ocr_ok and pattern_ok
            
            logger.info(
                f"{camera_name.capitalize()}: "
                f"OCR={text_similarity:.2f} ({'OK' if ocr_ok else 'NG'}), "
                f"Pattern={pattern_score:.2f} ({'OK' if pattern_ok else 'NG'}), "
                f"Result={'OK' if overall_ok else 'NG'}"
            )
            
            return CameraSideResult(
                camera_name=camera_name,
                ocr_text=ocr_text,
                text_similarity=text_similarity,
                pattern_score=pattern_score,
                ocr_ok=ocr_ok,
                pattern_ok=pattern_ok,
                overall_ok=overall_ok,
                capture_time_ms=capture_result.capture_time_ms,
                ocr_time_ms=ocr_time_ms,
                pattern_time_ms=pattern_time_ms,
                success=True
            )
            
        except Exception as e:
            logger.error(f"Processing {camera_name} failed: {e}")
            return CameraSideResult(
                camera_name=camera_name,
                success=False,
                error_message=str(e)
            )
    
    def _run_ocr(self, image) -> OCRResult:
        """
        Run OCR extraction (to be executed in thread pool)
        
        Args:
            image: Input image
            
        Returns:
            OCRResult object
        """
        try:
            return self.ocr_engine.extract_text(image)
        except Exception as e:
            logger.error(f"OCR extraction failed: {e}")
            return OCRResult(
                full_text="",
                success=False,
                error_message=str(e)
            )
    
    def _run_pattern_matching(
        self,
        image,
        template_image,
        threshold: float
    ) -> MatchResult:
        """
        Run pattern matching (to be executed in thread pool)
        
        Args:
            image: Input image
            template_image: Template image
            threshold: Match threshold
            
        Returns:
            MatchResult object
        """
        try:
            return self.pattern_matcher.match(image, template_image, threshold)
        except Exception as e:
            logger.error(f"Pattern matching failed: {e}")
            return MatchResult(
                score=0.0,
                position=(0, 0),
                orientation=0.0,
                matched=False,
                processing_time=0.0,
                error_message=str(e)
            )
    
    def _apply_dual_logic(
        self,
        upper_result: CameraSideResult,
        lower_result: CameraSideResult
    ) -> str:
        """
        Apply dual-result logic: OK chỉ khi cả 2 cameras đều OK
        
        Logic: final_ok = upper_ok AND lower_ok
        
        Args:
            upper_result: Upper camera result
            lower_result: Lower camera result
            
        Returns:
            "OK" or "NG"
        """
        # Check if both sides processed successfully
        if not upper_result.success or not lower_result.success:
            return "NG"
        
        # Apply AND logic
        final_ok = upper_result.overall_ok and lower_result.overall_ok
        
        result = "OK" if final_ok else "NG"
        
        logger.info(
            f"Dual-result logic: "
            f"Upper={'OK' if upper_result.overall_ok else 'NG'}, "
            f"Lower={'OK' if lower_result.overall_ok else 'NG'}, "
            f"Final={result}"
        )
        
        return result
    
    def _get_failure_reasons(
        self,
        upper_result: CameraSideResult,
        lower_result: CameraSideResult
    ) -> List[str]:
        """
        Get failure reasons nếu inspection NG
        
        Args:
            upper_result: Upper camera result
            lower_result: Lower camera result
            
        Returns:
            List of failure reasons
        """
        reasons = []
        
        # Upper camera failures
        if not upper_result.success:
            reasons.append(f"Upper camera: {upper_result.error_message}")
        elif not upper_result.overall_ok:
            if not upper_result.ocr_ok:
                reasons.append(
                    f"Upper camera: OCR similarity {upper_result.text_similarity:.2f} "
                    f"below threshold"
                )
            if not upper_result.pattern_ok:
                reasons.append(
                    f"Upper camera: Pattern score {upper_result.pattern_score:.2f} "
                    f"below threshold"
                )
        
        # Lower camera failures
        if not lower_result.success:
            reasons.append(f"Lower camera: {lower_result.error_message}")
        elif not lower_result.overall_ok:
            if not lower_result.ocr_ok:
                reasons.append(
                    f"Lower camera: OCR similarity {lower_result.text_similarity:.2f} "
                    f"below threshold"
                )
            if not lower_result.pattern_ok:
                reasons.append(
                    f"Lower camera: Pattern score {lower_result.pattern_score:.2f} "
                    f"below threshold"
                )
        
        return reasons
    
    def _save_scan_log(self, result: InspectionResult) -> None:
        """
        Save scan log to database
        
        Task 8.6: Performance monitoring và detailed metrics logging
        
        Args:
            result: InspectionResult to save
        """
        try:
            query = """
                INSERT INTO scan_logs (
                    template_id,
                    upper_ocr_text, upper_text_similarity, upper_pattern_score,
                    upper_ocr_ok, upper_pattern_ok, upper_overall_ok,
                    lower_ocr_text, lower_text_similarity, lower_pattern_score,
                    lower_ocr_ok, lower_pattern_ok, lower_overall_ok,
                    final_result, failure_reasons,
                    processing_time,
                    upper_capture_time, lower_capture_time,
                    upper_ocr_time, lower_ocr_time,
                    upper_pattern_time, lower_pattern_time
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            
            # Prepare failure reasons JSON
            import json
            failure_reasons_json = json.dumps(result.failure_reasons) if result.failure_reasons else None
            
            params = (
                result.template_id,
                # Upper camera
                result.upper_result.ocr_text if result.upper_result else "",
                result.upper_result.text_similarity if result.upper_result else 0.0,
                result.upper_result.pattern_score if result.upper_result else 0.0,
                result.upper_result.ocr_ok if result.upper_result else False,
                result.upper_result.pattern_ok if result.upper_result else False,
                result.upper_result.overall_ok if result.upper_result else False,
                # Lower camera
                result.lower_result.ocr_text if result.lower_result else "",
                result.lower_result.text_similarity if result.lower_result else 0.0,
                result.lower_result.pattern_score if result.lower_result else 0.0,
                result.lower_result.ocr_ok if result.lower_result else False,
                result.lower_result.pattern_ok if result.lower_result else False,
                result.lower_result.overall_ok if result.lower_result else False,
                # Final result
                result.final_result,
                failure_reasons_json,
                # Performance metrics
                result.processing_time_ms / 1000,  # Convert to seconds
                result.upper_result.capture_time_ms / 1000 if result.upper_result else 0.0,
                result.lower_result.capture_time_ms / 1000 if result.lower_result else 0.0,
                result.upper_result.ocr_time_ms / 1000 if result.upper_result else 0.0,
                result.lower_result.ocr_time_ms / 1000 if result.upper_result else 0.0,
                result.upper_result.pattern_time_ms / 1000 if result.upper_result else 0.0,
                result.lower_result.pattern_time_ms / 1000 if result.lower_result else 0.0
            )
            
            scan_id = self.db.execute_insert(query, params)
            logger.info(f"Scan log saved: ID={scan_id}")
            
            # Performance warning if > 1000ms
            if result.processing_time_ms > 1000:
                logger.warning(
                    f"⚠️ Performance target exceeded: {result.processing_time_ms:.2f}ms > 1000ms"
                )
            
        except Exception as e:
            logger.error(f"Failed to save scan log: {e}")


def create_inspection_controller(
    dual_camera: DualCameraHandler,
    db_path: str = "data/database/inspection.db",
    templates_dir: str = "templates"
) -> InspectionController:
    """
    Convenience function để tạo InspectionController
    
    Args:
        dual_camera: DualCameraHandler instance
        db_path: Database path
        templates_dir: Templates directory
        
    Returns:
        InspectionController instance
    """
    db = DatabaseManager(db_path)
    template_manager = TemplateManager(db, templates_dir)
    
    return InspectionController(dual_camera, template_manager, db)

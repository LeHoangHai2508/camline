# Design Document: Cam AI Dual-Camera Label Inspection System

## Overview

Hệ thống Cam AI Dual-Camera Label Inspection là một giải pháp kiểm tra nhãn tự động real-time sử dụng 2 camera (Upper và Lower) để kiểm tra cả hai mặt của sản phẩm trên dây chuyền sản xuất. Hệ thống kết hợp OCR (Optical Character Recognition) và Pattern Matching để so sánh với template được lưu trong SQLite database, với yêu cầu thời gian xử lý end-to-end dưới 1 giây.

### Mục tiêu thiết kế chính

1. **Performance**: Đạt thời gian xử lý end-to-end < 1000ms (mục tiêu < 800ms)
2. **Accuracy**: Đảm bảo độ chính xác cao trong OCR và Pattern Matching
3. **Reliability**: Xử lý lỗi graceful và logging chi tiết
4. **Maintainability**: Kiến trúc modular, dễ mở rộng và bảo trì
5. **Usability**: Giao diện người dùng trực quan, responsive

### Nguyên tắc thiết kế

- **Separation of Concerns**: Tách biệt rõ ràng giữa các module (Camera, OCR, Pattern Matching, Database, UI)
- **Concurrent Processing**: Xử lý song song 2 camera để tối ưu performance
- **Thread Safety**: Đảm bảo an toàn khi truy cập shared resources
- **Configuration-Driven**: Hệ thống có thể cấu hình linh hoạt qua config file
- **Fail-Fast**: Phát hiện và báo lỗi sớm, không để lỗi lan truyền

## Architecture

### High-Level Architecture


```mermaid
graph TB
    subgraph "Presentation Layer"
        UI[Tkinter UI Module]
    end
    
    subgraph "Application Layer"
        IC[Inspection Controller]
        TM[Template Manager]
        CM[Configuration Manager]
    end
    
    subgraph "Processing Layer"
        CH1[Camera Handler 1<br/>Upper Camera]
        CH2[Camera Handler 2<br/>Lower Camera]
        OCR[OCR Engine<br/>Tesseract/PaddleOCR]
        PM[Pattern Matcher<br/>OpenCV]
        RL[Result Logic]
    end
    
    subgraph "Data Layer"
        DB[(SQLite Database)]
        LOG[Logging System]
    end
    
    UI --> IC
    UI --> TM
    UI --> CM
    
    IC --> CH1
    IC --> CH2
    IC --> RL
    
    CH1 --> OCR
    CH1 --> PM
    CH2 --> OCR
    CH2 --> PM
    
    OCR --> RL
    PM --> RL
    
    TM --> DB
    IC --> DB
    RL --> DB
    
    IC --> LOG
    OCR --> LOG
    PM --> LOG
    CH1 --> LOG
    CH2 --> LOG
```

### Kiến trúc phân lớp

Hệ thống được thiết kế theo mô hình 4 lớp:

1. **Presentation Layer (UI Layer)**
   - Tkinter UI Module: Giao diện người dùng
   - Chịu trách nhiệm hiển thị kết quả, nhận input từ user
   - Giao tiếp với Application Layer qua event-driven mechanism

2. **Application Layer (Business Logic Layer)**
   - Inspection Controller: Điều phối toàn bộ quy trình inspection
   - Template Manager: Quản lý CRUD operations cho templates
   - Configuration Manager: Quản lý system configuration
   - Chứa business logic và orchestration

3. **Processing Layer (Core Processing Layer)**
   - Camera Handlers: Quản lý camera capture và preprocessing
   - OCR Engine: Thực hiện text recognition
   - Pattern Matcher: Thực hiện pattern matching
   - Result Logic: Kết hợp kết quả từ 2 camera
   - Xử lý song song để đạt performance requirement

4. **Data Layer (Persistence Layer)**
   - SQLite Database: Lưu trữ templates, scan logs, metadata
   - Logging System: Ghi log hệ thống
   - Đảm bảo data integrity và concurrent access

### Threading Architecture


```mermaid
sequenceDiagram
    participant UI as UI Thread<br/>(Tkinter Main)
    participant IC as Inspection Controller<br/>(Worker Thread)
    participant T1 as Camera 1 Thread<br/>(Upper)
    participant T2 as Camera 2 Thread<br/>(Lower)
    participant RL as Result Logic<br/>(Worker Thread)
    participant DB as Database<br/>(Thread-safe)
    
    UI->>IC: Trigger Inspection
    activate IC
    
    par Parallel Camera Processing
        IC->>T1: Start Capture & Process
        activate T1
        and
        IC->>T2: Start Capture & Process
        activate T2
    end
    
    T1->>T1: Capture Image (50ms)
    T1->>T1: OCR Processing (400ms)
    T1->>T1: Pattern Matching (300ms)
    T1-->>IC: Result 1 (750ms)
    deactivate T1
    
    T2->>T2: Capture Image (50ms)
    T2->>T2: OCR Processing (400ms)
    T2->>T2: Pattern Matching (300ms)
    T2-->>IC: Result 2 (750ms)
    deactivate T2
    
    IC->>RL: Combine Results
    activate RL
    RL->>RL: Apply AND Logic (10ms)
    RL-->>IC: Final Result
    deactivate RL
    
    IC->>DB: Save Scan Log (50ms)
    IC-->>UI: Update Display (100ms)
    deactivate IC
    
    Note over UI,DB: Total Time: ~810ms (< 1000ms requirement)
```

**Threading Strategy:**

Dựa trên nghiên cứu về Python threading vs multiprocessing cho image processing, hệ thống sử dụng **threading** thay vì multiprocessing vì:

1. **I/O-bound operations**: Camera capture và database operations là I/O-bound, threading hiệu quả hơn
2. **Shared memory**: Threading cho phép chia sẻ memory dễ dàng (templates, config) mà không cần serialization
3. **Lower overhead**: Threading có overhead thấp hơn multiprocessing (~0.34s vs ~2.39s theo benchmark YOLOv8)
4. **GIL impact minimal**: OCR và Pattern Matching sử dụng native C libraries (Tesseract, OpenCV) release GIL

**Thread Pool Design:**

- **Main Thread**: Tkinter UI event loop
- **Worker Thread Pool**: ThreadPoolExecutor với 4 workers
  - 2 threads cho camera processing (1 per camera)
  - 1 thread cho database operations
  - 1 thread cho logging
- **Thread Synchronization**: 
  - `threading.Lock` cho database access
  - `queue.Queue` cho inter-thread communication
  - `threading.Event` cho shutdown signaling

## Components and Interfaces

### 1. Camera Handler Module

**Responsibility**: Quản lý camera connection, image capture, và preprocessing

**Class: CameraHandler**

```python
class CameraHandler:
    """
    Quản lý một camera device và thực hiện image capture
    """
    
    def __init__(self, camera_id: int, config: CameraConfig):
        """
        Args:
            camera_id: ID của camera (0 cho Upper, 1 cho Lower)
            config: Configuration object chứa resolution, exposure, gain
        """
        pass
    
    def connect(self) -> bool:
        """
        Kết nối với camera device
        
        Returns:
            True nếu kết nối thành công, False nếu thất bại
        """
        pass
    
    def capture(self) -> Optional[np.ndarray]:
        """
        Chụp một frame từ camera
        
        Returns:
            numpy array chứa image data (BGR format) hoặc None nếu thất bại
            
        Performance: < 50ms
        """
        pass
    
    def preprocess(self, image: np.ndarray) -> np.ndarray:
        """
        Tiền xử lý image trước khi đưa vào OCR/Pattern Matching
        - Noise reduction (Gaussian blur)
        - Contrast enhancement (CLAHE)
        - Resize nếu cần
        
        Args:
            image: Raw image từ camera
            
        Returns:
            Preprocessed image
            
        Performance: < 50ms
        """
        pass
    
    def disconnect(self) -> None:
        """
        Ngắt kết nối camera và giải phóng resources
        """
        pass
    
    def get_status(self) -> CameraStatus:
        """
        Lấy trạng thái hiện tại của camera
        
        Returns:
            CameraStatus object chứa connection status, last capture time, error info
        """
        pass
```

**Data Structures:**

```python
@dataclass
class CameraConfig:
    camera_id: int
    resolution: Tuple[int, int]  # (width, height)
    fps: int
    exposure: float
    gain: float
    auto_focus: bool

@dataclass
class CameraStatus:
    connected: bool
    last_capture_time: Optional[datetime]
    error_message: Optional[str]
    frame_count: int
```

### 2. OCR Engine Module

**Responsibility**: Thực hiện text recognition từ images

**Class: OCREngine**

```python
class OCREngine(ABC):
    """
    Abstract base class cho OCR engines
    """
    
    @abstractmethod
    def extract_text(self, image: np.ndarray, roi: Optional[ROI] = None) -> OCRResult:
        """
        Trích xuất text từ image
        
        Args:
            image: Input image (preprocessed)
            roi: Region of Interest (optional), nếu None thì xử lý toàn bộ image
            
        Returns:
            OCRResult object chứa extracted text, confidence scores, bounding boxes
            
        Performance: < 400ms
        """
        pass
    
    @abstractmethod
    def calculate_similarity(self, extracted: str, template: str) -> float:
        """
        Tính similarity score giữa extracted text và template text
        Sử dụng normalized Levenshtein distance
        
        Args:
            extracted: Text được extract từ image
            template: Template text để so sánh
            
        Returns:
            Similarity score (0.0 - 1.0), 1.0 là match hoàn toàn
        """
        pass

class TesseractOCR(OCREngine):
    """
    Implementation sử dụng Tesseract OCR
    - Ưu điểm: Lightweight, fast trên clean documents, broad language support
    - Nhược điểm: Accuracy giảm trên noisy images (~85%)
    - Use case: Nhãn in rõ ràng, text đơn giản
    """
    pass

class PaddleOCR(OCREngine):
    """
    Implementation sử dụng PaddleOCR
    - Ưu điểm: Best speed-to-accuracy ratio, excellent cho CJK languages
    - Nhược điểm: Larger model size, cần GPU cho optimal performance
    - Use case: Nhãn phức tạp, multilingual, cần accuracy cao
    """
    pass
```

**Data Structures:**

```python
@dataclass
class ROI:
    x: int
    y: int
    width: int
    height: int

@dataclass
class TextRegion:
    text: str
    confidence: float
    bbox: Tuple[int, int, int, int]  # (x, y, width, height)

@dataclass
class OCRResult:
    full_text: str
    regions: List[TextRegion]
    processing_time: float
    success: bool
    error_message: Optional[str]
```

### 3. Pattern Matcher Module

**Responsibility**: Thực hiện pattern matching giữa captured image và template

**Class: PatternMatcher**

```python
class PatternMatcher:
    """
    Thực hiện template matching sử dụng OpenCV
    """
    
    def __init__(self, method: int = cv2.TM_CCOEFF_NORMED):
        """
        Args:
            method: OpenCV template matching method
                   - TM_CCOEFF_NORMED: Correlation coefficient (recommended)
                   - TM_CCORR_NORMED: Cross-correlation
        """
        pass
    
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
        pass
    
    def multi_scale_match(self, image: np.ndarray, template: np.ndarray,
                          scales: List[float], threshold: float = 0.85) -> MatchResult:
        """
        Thực hiện matching ở nhiều scales để handle size variations
        
        Args:
            image: Input image
            template: Template image
            scales: List of scale factors (e.g., [0.8, 1.0, 1.2])
            threshold: Match threshold
            
        Returns:
            Best match result across all scales
            
        Performance: < 500ms (slower but more robust)
        """
        pass
    
    def detect_orientation(self, image: np.ndarray, template: np.ndarray) -> float:
        """
        Phát hiện góc xoay của pattern trong image
        
        Returns:
            Rotation angle in degrees
        """
        pass
```

**Data Structures:**

```python
@dataclass
class MatchResult:
    score: float  # 0.0 - 1.0
    position: Tuple[int, int]  # (x, y) top-left corner
    orientation: float  # rotation angle in degrees
    matched: bool  # True if score >= threshold
    processing_time: float
    error_message: Optional[str]
```

### 4. Inspection Controller

**Responsibility**: Orchestrate toàn bộ inspection workflow

**Class: InspectionController**

```python
class InspectionController:
    """
    Controller chính điều phối inspection process
    """
    
    def __init__(self, config: SystemConfig, db: Database):
        self.config = config
        self.db = db
        self.camera_upper = CameraHandler(0, config.camera_upper)
        self.camera_lower = CameraHandler(1, config.camera_lower)
        self.ocr_engine = self._create_ocr_engine(config.ocr_engine_type)
        self.pattern_matcher = PatternMatcher(config.match_method)
        self.executor = ThreadPoolExecutor(max_workers=4)
        self.logger = logging.getLogger(__name__)
    
    def start_inspection(self, template_id: int) -> InspectionResult:
        """
        Thực hiện một inspection cycle
        
        Args:
            template_id: ID của template để so sánh
            
        Returns:
            InspectionResult object chứa kết quả từ cả 2 cameras và final result
            
        Performance: < 1000ms end-to-end
        
        Workflow:
        1. Load template từ database
        2. Parallel capture và process từ 2 cameras
        3. Apply dual-result logic (AND)
        4. Save scan log
        5. Return result
        """
        start_time = time.time()
        
        # Load template
        template = self.db.get_template(template_id)
        if not template:
            return InspectionResult(success=False, error="Template not found")
        
        # Parallel processing
        future_upper = self.executor.submit(
            self._process_camera, self.camera_upper, template, "upper"
        )
        future_lower = self.executor.submit(
            self._process_camera, self.camera_lower, template, "lower"
        )
        
        # Wait for results
        result_upper = future_upper.result(timeout=1.0)
        result_lower = future_lower.result(timeout=1.0)
        
        # Apply dual-result logic
        final_result = self._apply_dual_logic(result_upper, result_lower)
        
        # Calculate total time
        processing_time = time.time() - start_time
        final_result.processing_time = processing_time
        
        # Save to database
        self._save_scan_log(template_id, result_upper, result_lower, final_result)
        
        # Performance warning
        if processing_time > 1.0:
            self.logger.warning(f"Processing time exceeded 1s: {processing_time:.3f}s")
        
        return final_result
    
    def _process_camera(self, camera: CameraHandler, template: Template, 
                       camera_name: str) -> CameraResult:
        """
        Xử lý một camera: capture -> OCR -> Pattern Matching
        
        Performance: < 750ms
        """
        # Capture
        image = camera.capture()
        if image is None:
            return CameraResult(success=False, error="Capture failed")
        
        # Preprocess
        image = camera.preprocess(image)
        
        # Parallel OCR và Pattern Matching
        ocr_future = self.executor.submit(
            self.ocr_engine.extract_text, image, template.ocr_roi
        )
        pattern_future = self.executor.submit(
            self.pattern_matcher.match, image, template.pattern_image, 
            template.match_threshold
        )
        
        ocr_result = ocr_future.result()
        pattern_result = pattern_future.result()
        
        # Calculate similarity
        text_similarity = self.ocr_engine.calculate_similarity(
            ocr_result.full_text, template.expected_text
        )
        
        # Determine OK/NG
        ocr_ok = text_similarity >= template.text_threshold
        pattern_ok = pattern_result.matched
        
        return CameraResult(
            camera_name=camera_name,
            ocr_result=ocr_result,
            pattern_result=pattern_result,
            text_similarity=text_similarity,
            ocr_ok=ocr_ok,
            pattern_ok=pattern_ok,
            overall_ok=ocr_ok and pattern_ok,
            success=True
        )
    
    def _apply_dual_logic(self, result_upper: CameraResult, 
                         result_lower: CameraResult) -> InspectionResult:
        """
        Apply AND logic: Final OK chỉ khi cả 2 cameras đều OK
        
        Performance: < 10ms
        """
        final_ok = result_upper.overall_ok and result_lower.overall_ok
        
        failure_reasons = []
        if not result_upper.overall_ok:
            failure_reasons.append(f"Upper camera: OCR={result_upper.ocr_ok}, Pattern={result_upper.pattern_ok}")
        if not result_lower.overall_ok:
            failure_reasons.append(f"Lower camera: OCR={result_lower.ocr_ok}, Pattern={result_lower.pattern_ok}")
        
        return InspectionResult(
            final_result="OK" if final_ok else "NG",
            upper_result=result_upper,
            lower_result=result_lower,
            failure_reasons=failure_reasons if not final_ok else None,
            success=True
        )
```

**Data Structures:**

```python
@dataclass
class CameraResult:
    camera_name: str
    ocr_result: OCRResult
    pattern_result: MatchResult
    text_similarity: float
    ocr_ok: bool
    pattern_ok: bool
    overall_ok: bool
    success: bool
    error: Optional[str] = None

@dataclass
class InspectionResult:
    final_result: str  # "OK" or "NG"
    upper_result: CameraResult
    lower_result: CameraResult
    processing_time: float
    failure_reasons: Optional[List[str]]
    success: bool
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
```

### 5. Template Manager

**Responsibility**: Quản lý CRUD operations cho templates

**Class: TemplateManager**

```python
class TemplateManager:
    """
    Quản lý templates trong database
    """
    
    def __init__(self, db: Database):
        self.db = db
        self.logger = logging.getLogger(__name__)
    
    def create_template(self, name: str, upper_image: np.ndarray, 
                       lower_image: np.ndarray, ocr_engine: OCREngine) -> int:
        """
        Tạo template mới từ reference images
        
        Args:
            name: Tên template
            upper_image: Reference image từ upper camera
            lower_image: Reference image từ lower camera
            ocr_engine: OCR engine để extract expected text
            
        Returns:
            template_id của template mới tạo
        """
        # Extract OCR text từ reference images
        upper_ocr = ocr_engine.extract_text(upper_image)
        lower_ocr = ocr_engine.extract_text(lower_image)
        
        # Save images
        upper_path = self._save_template_image(name, "upper", upper_image)
        lower_path = self._save_template_image(name, "lower", lower_image)
        
        # Create template record
        template = Template(
            name=name,
            upper_image_path=upper_path,
            lower_image_path=lower_path,
            upper_expected_text=upper_ocr.full_text,
            lower_expected_text=lower_ocr.full_text,
            text_threshold=0.85,  # default
            match_threshold=0.85,  # default
            created_at=datetime.now()
        )
        
        template_id = self.db.insert_template(template)
        self.logger.info(f"Created template: {name} (ID: {template_id})")
        
        return template_id
    
    def update_template(self, template_id: int, updates: Dict[str, Any]) -> bool:
        """
        Cập nhật template
        
        Args:
            template_id: ID của template
            updates: Dictionary chứa các fields cần update
            
        Returns:
            True nếu update thành công
        """
        pass
    
    def delete_template(self, template_id: int) -> bool:
        """
        Xóa template
        """
        pass
    
    def get_template(self, template_id: int) -> Optional[Template]:
        """
        Lấy template theo ID
        """
        pass
    
    def list_templates(self) -> List[Template]:
        """
        List tất cả templates
        """
        pass
    
    def export_template(self, template_id: int, filepath: str) -> bool:
        """
        Export template ra JSON file
        """
        pass
    
    def import_template(self, filepath: str) -> int:
        """
        Import template từ JSON file
        
        Returns:
            template_id của template được import
        """
        pass
```

### 6. Configuration Manager

**Responsibility**: Quản lý system configuration

**Class: ConfigurationManager**

```python
class ConfigurationManager:
    """
    Quản lý system configuration
    """
    
    def __init__(self, config_file: str = "config.json"):
        self.config_file = config_file
        self.config = self._load_config()
    
    def _load_config(self) -> SystemConfig:
        """
        Load configuration từ file, sử dụng defaults nếu file không tồn tại
        """
        if os.path.exists(self.config_file):
            with open(self.config_file, 'r') as f:
                data = json.load(f)
                return SystemConfig(**data)
        else:
            return self._get_default_config()
    
    def _get_default_config(self) -> SystemConfig:
        """
        Trả về default configuration
        """
        return SystemConfig(
            camera_upper=CameraConfig(
                camera_id=0,
                resolution=(1920, 1080),
                fps=30,
                exposure=0.5,
                gain=1.0,
                auto_focus=True
            ),
            camera_lower=CameraConfig(
                camera_id=1,
                resolution=(1920, 1080),
                fps=30,
                exposure=0.5,
                gain=1.0,
                auto_focus=True
            ),
            ocr_engine_type="tesseract",  # or "paddleocr"
            match_method=cv2.TM_CCOEFF_NORMED,
            processing_timeout=1.0,
            log_level="INFO",
            database_path="inspection.db"
        )
    
    def save_config(self) -> bool:
        """
        Lưu configuration ra file
        """
        pass
    
    def update_config(self, updates: Dict[str, Any]) -> bool:
        """
        Cập nhật configuration và validate
        """
        pass
    
    def validate_config(self, config: SystemConfig) -> Tuple[bool, Optional[str]]:
        """
        Validate configuration values
        
        Returns:
            (is_valid, error_message)
        """
        pass
```

## Data Models

### Database Schema


**SQLite Database Schema:**

```sql
-- Templates table
CREATE TABLE templates (
    template_id INTEGER PRIMARY KEY AUTOINCREMENT,
    template_name TEXT NOT NULL UNIQUE,
    upper_image_path TEXT NOT NULL,
    lower_image_path TEXT NOT NULL,
    upper_expected_text TEXT,
    lower_expected_text TEXT,
    upper_ocr_roi TEXT,  -- JSON: {"x": 0, "y": 0, "width": 100, "height": 100}
    lower_ocr_roi TEXT,  -- JSON
    text_threshold REAL DEFAULT 0.85,
    match_threshold REAL DEFAULT 0.85,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    active BOOLEAN DEFAULT 1
);

CREATE INDEX idx_templates_name ON templates(template_name);
CREATE INDEX idx_templates_active ON templates(active);

-- Scan logs table
CREATE TABLE scan_logs (
    scan_id INTEGER PRIMARY KEY AUTOINCREMENT,
    template_id INTEGER NOT NULL,
    scan_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Upper camera results
    upper_ocr_text TEXT,
    upper_text_similarity REAL,
    upper_ocr_ok BOOLEAN,
    upper_pattern_score REAL,
    upper_pattern_ok BOOLEAN,
    upper_overall_ok BOOLEAN,
    
    -- Lower camera results
    lower_ocr_text TEXT,
    lower_text_similarity REAL,
    lower_ocr_ok BOOLEAN,
    lower_pattern_score REAL,
    lower_pattern_ok BOOLEAN,
    lower_overall_ok BOOLEAN,
    
    -- Final result
    final_result TEXT CHECK(final_result IN ('OK', 'NG')),
    failure_reasons TEXT,  -- JSON array
    
    -- Performance metrics
    processing_time REAL,
    upper_capture_time REAL,
    lower_capture_time REAL,
    upper_ocr_time REAL,
    lower_ocr_time REAL,
    upper_pattern_time REAL,
    lower_pattern_time REAL,
    
    FOREIGN KEY (template_id) REFERENCES templates(template_id)
);

CREATE INDEX idx_scan_logs_timestamp ON scan_logs(scan_timestamp);
CREATE INDEX idx_scan_logs_template ON scan_logs(template_id);
CREATE INDEX idx_scan_logs_result ON scan_logs(final_result);

-- System metadata table
CREATE TABLE system_metadata (
    key TEXT PRIMARY KEY,
    value TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Performance metrics table (aggregated statistics)
CREATE TABLE performance_metrics (
    metric_id INTEGER PRIMARY KEY AUTOINCREMENT,
    metric_date DATE DEFAULT CURRENT_DATE,
    total_scans INTEGER DEFAULT 0,
    ok_count INTEGER DEFAULT 0,
    ng_count INTEGER DEFAULT 0,
    avg_processing_time REAL,
    min_processing_time REAL,
    max_processing_time REAL,
    avg_ocr_time REAL,
    avg_pattern_time REAL
);

CREATE UNIQUE INDEX idx_performance_date ON performance_metrics(metric_date);
```

**Database Optimization Strategies:**

Dựa trên nghiên cứu về SQLite performance, hệ thống áp dụng các optimization sau:

1. **WAL Mode (Write-Ahead Logging)**
   ```sql
   PRAGMA journal_mode=WAL;
   ```
   - Cho phép concurrent reads trong khi write
   - Cải thiện write performance
   - Giảm "database is locked" errors

2. **Synchronous Mode**
   ```sql
   PRAGMA synchronous=NORMAL;
   ```
   - Balance giữa safety và performance
   - Đủ an toàn cho application-level database

3. **Memory-Mapped I/O**
   ```sql
   PRAGMA mmap_size=268435456;  -- 256MB
   ```
   - Tăng tốc read operations
   - Giảm system calls

4. **Connection Pooling**
   - Sử dụng connection pool với max 5 connections
   - Reuse connections thay vì tạo mới mỗi lần

5. **Batch Inserts**
   - Sử dụng transactions cho multiple inserts
   - Commit theo batch thay vì từng record

6. **Prepared Statements**
   - Cache prepared statements để tránh re-parsing
   - Tăng tốc repeated queries

**Database Access Layer:**

```python
class Database:
    """
    Thread-safe database access layer
    """
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.lock = threading.Lock()
        self._init_database()
        self._optimize_database()
    
    def _init_database(self):
        """
        Khởi tạo database schema nếu chưa tồn tại
        """
        with self.get_connection() as conn:
            conn.executescript(SCHEMA_SQL)
    
    def _optimize_database(self):
        """
        Áp dụng optimization pragmas
        """
        with self.get_connection() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA mmap_size=268435456")
            conn.execute("PRAGMA temp_store=MEMORY")
            conn.execute("PRAGMA cache_size=-64000")  # 64MB cache
    
    @contextmanager
    def get_connection(self):
        """
        Context manager cho database connection
        Thread-safe với lock
        """
        with self.lock:
            conn = sqlite3.connect(self.db_path, timeout=5.0)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
                conn.commit()
            except Exception as e:
                conn.rollback()
                raise
            finally:
                conn.close()
    
    def insert_template(self, template: Template) -> int:
        """
        Insert template vào database
        
        Returns:
            template_id
            
        Performance: < 10ms
        """
        with self.get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO templates (
                    template_name, upper_image_path, lower_image_path,
                    upper_expected_text, lower_expected_text,
                    upper_ocr_roi, lower_ocr_roi,
                    text_threshold, match_threshold
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                template.name,
                template.upper_image_path,
                template.lower_image_path,
                template.upper_expected_text,
                template.lower_expected_text,
                json.dumps(template.upper_ocr_roi) if template.upper_ocr_roi else None,
                json.dumps(template.lower_ocr_roi) if template.lower_ocr_roi else None,
                template.text_threshold,
                template.match_threshold
            ))
            return cursor.lastrowid
    
    def insert_scan_log(self, scan_log: ScanLog) -> int:
        """
        Insert scan log vào database
        
        Performance: < 50ms
        """
        with self.get_connection() as conn:
            cursor = conn.execute("""
                INSERT INTO scan_logs (
                    template_id, upper_ocr_text, upper_text_similarity,
                    upper_ocr_ok, upper_pattern_score, upper_pattern_ok,
                    upper_overall_ok, lower_ocr_text, lower_text_similarity,
                    lower_ocr_ok, lower_pattern_score, lower_pattern_ok,
                    lower_overall_ok, final_result, failure_reasons,
                    processing_time, upper_capture_time, lower_capture_time,
                    upper_ocr_time, lower_ocr_time, upper_pattern_time,
                    lower_pattern_time
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                scan_log.template_id,
                scan_log.upper_ocr_text,
                scan_log.upper_text_similarity,
                scan_log.upper_ocr_ok,
                scan_log.upper_pattern_score,
                scan_log.upper_pattern_ok,
                scan_log.upper_overall_ok,
                scan_log.lower_ocr_text,
                scan_log.lower_text_similarity,
                scan_log.lower_ocr_ok,
                scan_log.lower_pattern_score,
                scan_log.lower_pattern_ok,
                scan_log.lower_overall_ok,
                scan_log.final_result,
                json.dumps(scan_log.failure_reasons) if scan_log.failure_reasons else None,
                scan_log.processing_time,
                scan_log.upper_capture_time,
                scan_log.lower_capture_time,
                scan_log.upper_ocr_time,
                scan_log.lower_ocr_time,
                scan_log.upper_pattern_time,
                scan_log.lower_pattern_time
            ))
            return cursor.lastrowid
    
    def get_template(self, template_id: int) -> Optional[Template]:
        """
        Lấy template theo ID
        
        Performance: < 5ms (with index)
        """
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM templates WHERE template_id = ?",
                (template_id,)
            ).fetchone()
            
            if row:
                return Template.from_db_row(row)
            return None
    
    def get_scan_logs(self, template_id: Optional[int] = None,
                     start_date: Optional[datetime] = None,
                     end_date: Optional[datetime] = None,
                     result_filter: Optional[str] = None,
                     limit: int = 100) -> List[ScanLog]:
        """
        Query scan logs với filters
        
        Performance: < 50ms (with indexes)
        """
        query = "SELECT * FROM scan_logs WHERE 1=1"
        params = []
        
        if template_id:
            query += " AND template_id = ?"
            params.append(template_id)
        
        if start_date:
            query += " AND scan_timestamp >= ?"
            params.append(start_date)
        
        if end_date:
            query += " AND scan_timestamp <= ?"
            params.append(end_date)
        
        if result_filter:
            query += " AND final_result = ?"
            params.append(result_filter)
        
        query += " ORDER BY scan_timestamp DESC LIMIT ?"
        params.append(limit)
        
        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [ScanLog.from_db_row(row) for row in rows]
```

### Data Flow


```mermaid
flowchart TD
    Start([User Triggers Inspection]) --> LoadTemplate[Load Template from DB]
    LoadTemplate --> ParallelStart{Parallel Processing}
    
    ParallelStart --> Upper1[Upper Camera: Capture]
    ParallelStart --> Lower1[Lower Camera: Capture]
    
    Upper1 --> Upper2[Upper: Preprocess]
    Lower1 --> Lower2[Lower: Preprocess]
    
    Upper2 --> UpperParallel{Parallel OCR & Pattern}
    Lower2 --> LowerParallel{Parallel OCR & Pattern}
    
    UpperParallel --> UpperOCR[Upper: OCR Extract]
    UpperParallel --> UpperPattern[Upper: Pattern Match]
    
    LowerParallel --> LowerOCR[Lower: OCR Extract]
    LowerParallel --> LowerPattern[Lower: Pattern Match]
    
    UpperOCR --> UpperSim[Upper: Calculate Similarity]
    UpperPattern --> UpperEval[Upper: Evaluate Match]
    
    LowerOCR --> LowerSim[Lower: Calculate Similarity]
    LowerPattern --> LowerEval[Lower: Evaluate Match]
    
    UpperSim --> UpperResult[Upper: Determine OK/NG]
    UpperEval --> UpperResult
    
    LowerSim --> LowerResult[Lower: Determine OK/NG]
    LowerEval --> LowerResult
    
    UpperResult --> DualLogic[Apply Dual-Result Logic<br/>OK = Upper OK AND Lower OK]
    LowerResult --> DualLogic
    
    DualLogic --> SaveLog[Save Scan Log to DB]
    SaveLog --> UpdateUI[Update UI Display]
    UpdateUI --> CheckPerf{Processing Time > 1s?}
    
    CheckPerf -->|Yes| LogWarning[Log Performance Warning]
    CheckPerf -->|No| End([Return Result])
    LogWarning --> End
    
    style Start fill:#e1f5e1
    style End fill:#e1f5e1
    style ParallelStart fill:#fff4e1
    style UpperParallel fill:#fff4e1
    style LowerParallel fill:#fff4e1
    style DualLogic fill:#ffe1e1
    style CheckPerf fill:#e1f0ff
```

**Data Flow Description:**

1. **Initialization Phase** (< 50ms)
   - User triggers inspection từ UI
   - Load template configuration từ database
   - Validate template data

2. **Parallel Capture Phase** (< 200ms)
   - Upper và Lower cameras capture đồng thời
   - Validate captured images (non-empty, valid dimensions)
   - Preprocess images (noise reduction, contrast enhancement)

3. **Parallel Processing Phase** (< 750ms)
   - Mỗi camera xử lý độc lập trong separate thread
   - Trong mỗi camera thread:
     - OCR và Pattern Matching chạy song song
     - OCR: Extract text → Calculate similarity với template
     - Pattern: Match với template → Calculate score
     - Evaluate OK/NG cho từng component

4. **Result Aggregation Phase** (< 10ms)
   - Collect results từ cả 2 cameras
   - Apply dual-result logic (AND operation)
   - Generate failure reasons nếu NG

5. **Persistence Phase** (< 50ms)
   - Save scan log vào database
   - Update performance metrics

6. **UI Update Phase** (< 100ms)
   - Update display với kết quả mới
   - Show images, scores, và final result
   - Display processing time

**Performance Budget Breakdown:**

| Phase | Target Time | Critical Path |
|-------|-------------|---------------|
| Initialization | 50ms | Database query |
| Capture (parallel) | 200ms | Camera I/O |
| OCR (parallel per camera) | 400ms | CPU-bound |
| Pattern Match (parallel per camera) | 300ms | CPU-bound |
| Result Logic | 10ms | CPU-bound |
| Database Save | 50ms | I/O-bound |
| UI Update | 100ms | UI rendering |
| **Total (worst case)** | **810ms** | **< 1000ms target** |

**Note**: OCR và Pattern Matching chạy song song trong mỗi camera thread, nên thời gian thực tế là max(OCR, Pattern) ≈ 400ms, không phải 700ms.

## Error Handling

### Error Categories

1. **Camera Errors**
   - Connection failure
   - Capture timeout
   - Invalid image data
   - Device disconnection

2. **Processing Errors**
   - OCR extraction failure
   - Pattern matching failure
   - Timeout exceeded
   - Memory errors

3. **Database Errors**
   - Connection failure
   - Query timeout
   - Constraint violations
   - Disk full

4. **Configuration Errors**
   - Invalid config values
   - Missing required fields
   - File not found

### Error Handling Strategy

```python
class InspectionError(Exception):
    """Base exception cho inspection system"""
    pass

class CameraError(InspectionError):
    """Camera-related errors"""
    pass

class ProcessingError(InspectionError):
    """Processing-related errors"""
    pass

class DatabaseError(InspectionError):
    """Database-related errors"""
    pass

class ConfigurationError(InspectionError):
    """Configuration-related errors"""
    pass
```

**Error Handling Principles:**

1. **Fail-Fast**: Phát hiện lỗi sớm và báo ngay
2. **Graceful Degradation**: Hệ thống tiếp tục hoạt động nếu có thể
3. **Detailed Logging**: Log đầy đủ context để troubleshoot
4. **User Notification**: Thông báo lỗi rõ ràng cho user
5. **Retry Logic**: Retry cho transient errors (database, network)

**Retry Strategy:**

```python
def retry_on_error(max_retries=3, delay=0.1, backoff=2.0):
    """
    Decorator để retry function khi gặp lỗi
    
    Args:
        max_retries: Số lần retry tối đa
        delay: Delay ban đầu (seconds)
        backoff: Backoff multiplier cho mỗi retry
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            current_delay = delay
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except (DatabaseError, IOError) as e:
                    if attempt == max_retries:
                        raise
                    logger.warning(
                        f"Attempt {attempt + 1} failed: {e}. "
                        f"Retrying in {current_delay}s..."
                    )
                    time.sleep(current_delay)
                    current_delay *= backoff
        return wrapper
    return decorator
```

**Error Handling Examples:**

```python
# Camera error handling
def capture_with_error_handling(camera: CameraHandler) -> np.ndarray:
    try:
        image = camera.capture()
        if image is None:
            raise CameraError(f"Camera {camera.camera_id} returned None")
        if image.size == 0:
            raise CameraError(f"Camera {camera.camera_id} returned empty image")
        return image
    except CameraError as e:
        logger.error(f"Camera error: {e}")
        # Attempt reconnection
        if camera.reconnect():
            logger.info(f"Camera {camera.camera_id} reconnected successfully")
            return camera.capture()
        else:
            raise

# Database error handling with retry
@retry_on_error(max_retries=3, delay=0.1)
def save_scan_log_with_retry(db: Database, scan_log: ScanLog) -> int:
    try:
        return db.insert_scan_log(scan_log)
    except sqlite3.OperationalError as e:
        if "database is locked" in str(e):
            raise DatabaseError("Database locked") from e
        raise

# Processing timeout handling
def process_with_timeout(func, timeout=1.0):
    """
    Execute function với timeout
    """
    future = executor.submit(func)
    try:
        return future.result(timeout=timeout)
    except TimeoutError:
        logger.error(f"Processing timeout after {timeout}s")
        future.cancel()
        raise ProcessingError(f"Processing exceeded {timeout}s timeout")
```

### Logging Strategy

**Log Levels:**

- **DEBUG**: Detailed diagnostic information (disabled in production)
- **INFO**: General informational messages (inspection results, performance metrics)
- **WARNING**: Warning messages (performance degradation, retry attempts)
- **ERROR**: Error messages (failures that don't stop the system)
- **CRITICAL**: Critical errors (system cannot continue)

**Log Format:**

```python
LOG_FORMAT = (
    '%(asctime)s - %(name)s - %(levelname)s - '
    '[%(filename)s:%(lineno)d] - %(message)s'
)

# Example log output:
# 2025-01-15 10:30:45,123 - InspectionController - INFO - [controller.py:145] - Inspection completed: OK (processing_time=785ms)
```

**Log Rotation:**

```python
import logging
from logging.handlers import RotatingFileHandler

def setup_logging(log_level: str = "INFO"):
    """
    Setup logging với rotation
    """
    logger = logging.getLogger()
    logger.setLevel(log_level)
    
    # File handler với rotation
    file_handler = RotatingFileHandler(
        'inspection.log',
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5
    )
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(file_handler)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(console_handler)
```

**Structured Logging:**

```python
def log_inspection_result(result: InspectionResult):
    """
    Log inspection result với structured data
    """
    logger.info(
        "Inspection completed",
        extra={
            'final_result': result.final_result,
            'processing_time': result.processing_time,
            'upper_ok': result.upper_result.overall_ok,
            'lower_ok': result.lower_result.overall_ok,
            'upper_ocr_similarity': result.upper_result.text_similarity,
            'lower_ocr_similarity': result.lower_result.text_similarity,
            'upper_pattern_score': result.upper_result.pattern_result.score,
            'lower_pattern_score': result.lower_result.pattern_result.score
        }
    )
```

## Testing Strategy

### Testing Approach

Hệ thống sử dụng **dual testing approach** kết hợp unit tests và integration tests:

1. **Unit Tests**: Verify specific examples, edge cases, error conditions
2. **Integration Tests**: Verify end-to-end workflows và component interactions
3. **Performance Tests**: Verify performance requirements (< 1s processing time)

**Note**: Property-based testing (PBT) **KHÔNG áp dụng** cho hệ thống này vì:
- Hệ thống chủ yếu là I/O-bound operations (camera capture, database access)
- OCR và Pattern Matching sử dụng external libraries (Tesseract, OpenCV) đã được test kỹ
- Không có universal properties phù hợp để test với PBT
- Integration tests và example-based tests phù hợp hơn cho computer vision system

### Unit Testing

**Test Framework**: pytest

**Test Coverage Targets:**
- Code coverage: > 80%
- Critical paths: 100%

**Unit Test Categories:**

1. **Camera Handler Tests**
```python
def test_camera_connect_success():
    """Test camera connection thành công"""
    camera = CameraHandler(0, default_config)
    assert camera.connect() == True
    assert camera.get_status().connected == True

def test_camera_capture_returns_valid_image():
    """Test capture trả về valid image"""
    camera = CameraHandler(0, default_config)
    camera.connect()
    image = camera.capture()
    assert image is not None
    assert image.shape == (1080, 1920, 3)

def test_camera_capture_failure_returns_none():
    """Test capture failure trả về None"""
    camera = CameraHandler(99, default_config)  # Invalid camera ID
    assert camera.connect() == False
    assert camera.capture() is None

def test_camera_preprocess_reduces_noise():
    """Test preprocessing giảm noise"""
    camera = CameraHandler(0, default_config)
    noisy_image = create_noisy_test_image()
    processed = camera.preprocess(noisy_image)
    assert calculate_noise_level(processed) < calculate_noise_level(noisy_image)
```

2. **OCR Engine Tests**
```python
def test_tesseract_extract_text_simple():
    """Test Tesseract extract text từ simple image"""
    ocr = TesseractOCR()
    image = create_test_image_with_text("HELLO WORLD")
    result = ocr.extract_text(image)
    assert result.success == True
    assert "HELLO WORLD" in result.full_text

def test_paddleocr_extract_text_multilingual():
    """Test PaddleOCR extract multilingual text"""
    ocr = PaddleOCR()
    image = create_test_image_with_text("Hello 你好")
    result = ocr.extract_text(image)
    assert result.success == True
    assert "Hello" in result.full_text
    assert "你好" in result.full_text

def test_ocr_similarity_calculation():
    """Test similarity calculation"""
    ocr = TesseractOCR()
    assert ocr.calculate_similarity("HELLO", "HELLO") == 1.0
    assert ocr.calculate_similarity("HELLO", "HELO") > 0.8
    assert ocr.calculate_similarity("HELLO", "WORLD") < 0.5

def test_ocr_empty_image_returns_error():
    """Test OCR với empty image"""
    ocr = TesseractOCR()
    empty_image = np.zeros((100, 100, 3), dtype=np.uint8)
    result = ocr.extract_text(empty_image)
    assert result.success == False
    assert result.error_message is not None
```

3. **Pattern Matcher Tests**
```python
def test_pattern_match_exact():
    """Test pattern matching với exact match"""
    matcher = PatternMatcher()
    template = load_test_template()
    image = template.copy()  # Exact copy
    result = matcher.match(image, template)
    assert result.matched == True
    assert result.score > 0.95

def test_pattern_match_with_noise():
    """Test pattern matching với noisy image"""
    matcher = PatternMatcher()
    template = load_test_template()
    noisy_image = add_noise(template)
    result = matcher.match(noisy_image, template, threshold=0.80)
    assert result.matched == True
    assert result.score > 0.80

def test_pattern_match_different_image():
    """Test pattern matching với completely different image"""
    matcher = PatternMatcher()
    template = load_test_template()
    different_image = load_different_image()
    result = matcher.match(different_image, template)
    assert result.matched == False
    assert result.score < 0.85

def test_multi_scale_match():
    """Test multi-scale matching"""
    matcher = PatternMatcher()
    template = load_test_template()
    scaled_image = cv2.resize(template, None, fx=1.2, fy=1.2)
    result = matcher.multi_scale_match(scaled_image, template, scales=[0.8, 1.0, 1.2])
    assert result.matched == True
```

4. **Dual-Result Logic Tests**
```python
def test_dual_logic_both_ok():
    """Test dual logic khi cả 2 cameras OK"""
    upper_result = create_camera_result(overall_ok=True)
    lower_result = create_camera_result(overall_ok=True)
    final = apply_dual_logic(upper_result, lower_result)
    assert final.final_result == "OK"
    assert final.failure_reasons is None

def test_dual_logic_upper_ng():
    """Test dual logic khi upper camera NG"""
    upper_result = create_camera_result(overall_ok=False)
    lower_result = create_camera_result(overall_ok=True)
    final = apply_dual_logic(upper_result, lower_result)
    assert final.final_result == "NG"
    assert "Upper camera" in final.failure_reasons[0]

def test_dual_logic_both_ng():
    """Test dual logic khi cả 2 cameras NG"""
    upper_result = create_camera_result(overall_ok=False)
    lower_result = create_camera_result(overall_ok=False)
    final = apply_dual_logic(upper_result, lower_result)
    assert final.final_result == "NG"
    assert len(final.failure_reasons) == 2
```

5. **Database Tests**
```python
def test_insert_template():
    """Test insert template vào database"""
    db = Database(":memory:")
    template = create_test_template()
    template_id = db.insert_template(template)
    assert template_id > 0
    
    retrieved = db.get_template(template_id)
    assert retrieved.name == template.name

def test_insert_scan_log():
    """Test insert scan log"""
    db = Database(":memory:")
    scan_log = create_test_scan_log()
    scan_id = db.insert_scan_log(scan_log)
    assert scan_id > 0

def test_concurrent_database_access():
    """Test concurrent database access"""
    db = Database(":memory:")
    
    def insert_logs():
        for i in range(10):
            db.insert_scan_log(create_test_scan_log())
    
    threads = [threading.Thread(target=insert_logs) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    # Verify all logs inserted
    logs = db.get_scan_logs(limit=100)
    assert len(logs) == 50

def test_database_retry_on_locked():
    """Test retry logic khi database locked"""
    db = Database(":memory:")
    
    @retry_on_error(max_retries=3)
    def insert_with_lock():
        # Simulate lock
        return db.insert_scan_log(create_test_scan_log())
    
    # Should succeed after retries
    scan_id = insert_with_lock()
    assert scan_id > 0
```

### Integration Testing

**Integration Test Scenarios:**

1. **End-to-End Inspection Flow**
```python
def test_full_inspection_cycle():
    """Test complete inspection cycle từ trigger đến result"""
    # Setup
    controller = InspectionController(test_config, test_db)
    template_id = setup_test_template()
    
    # Execute
    result = controller.start_inspection(template_id)
    
    # Verify
    assert result.success == True
    assert result.final_result in ["OK", "NG"]
    assert result.processing_time < 1.0
    assert result.upper_result is not None
    assert result.lower_result is not None
    
    # Verify database
    logs = test_db.get_scan_logs(template_id=template_id, limit=1)
    assert len(logs) == 1
    assert logs[0].final_result == result.final_result
```

2. **Template Management Flow**
```python
def test_template_create_and_use():
    """Test tạo template và sử dụng trong inspection"""
    # Create template
    manager = TemplateManager(test_db)
    upper_image = load_test_image("upper_ref.jpg")
    lower_image = load_test_image("lower_ref.jpg")
    template_id = manager.create_template("Test Product", upper_image, lower_image, ocr_engine)
    
    # Use template in inspection
    controller = InspectionController(test_config, test_db)
    result = controller.start_inspection(template_id)
    
    assert result.success == True
```

3. **Error Recovery Flow**
```python
def test_camera_failure_recovery():
    """Test recovery khi camera failure"""
    controller = InspectionController(test_config, test_db)
    
    # Simulate camera failure
    controller.camera_upper.disconnect()
    
    # Attempt inspection
    result = controller.start_inspection(template_id)
    
    # Should return NG with error
    assert result.success == False
    assert "camera" in result.error.lower()
```

### Performance Testing

**Performance Test Cases:**

```python
def test_processing_time_under_1_second():
    """Test processing time < 1s"""
    controller = InspectionController(test_config, test_db)
    template_id = setup_test_template()
    
    times = []
    for _ in range(10):
        result = controller.start_inspection(template_id)
        times.append(result.processing_time)
    
    avg_time = sum(times) / len(times)
    max_time = max(times)
    
    assert max_time < 1.0, f"Max time {max_time}s exceeded 1s"
    assert avg_time < 0.8, f"Avg time {avg_time}s exceeded 800ms target"

def test_concurrent_inspections():
    """Test multiple concurrent inspections"""
    controller = InspectionController(test_config, test_db)
    template_id = setup_test_template()
    
    def run_inspection():
        return controller.start_inspection(template_id)
    
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(run_inspection) for _ in range(10)]
        results = [f.result() for f in futures]
    
    # All should succeed
    assert all(r.success for r in results)
    
    # All should be under 1s
    assert all(r.processing_time < 1.0 for r in results)

def test_database_performance():
    """Test database insert performance"""
    db = Database(":memory:")
    
    start = time.time()
    for _ in range(100):
        db.insert_scan_log(create_test_scan_log())
    elapsed = time.time() - start
    
    avg_time = elapsed / 100
    assert avg_time < 0.05, f"Avg insert time {avg_time}s exceeded 50ms"
```

### Test Data Management

**Test Fixtures:**

```python
@pytest.fixture
def test_config():
    """Provide test configuration"""
    return SystemConfig(
        camera_upper=CameraConfig(camera_id=0, resolution=(640, 480), fps=30),
        camera_lower=CameraConfig(camera_id=1, resolution=(640, 480), fps=30),
        ocr_engine_type="tesseract",
        processing_timeout=1.0
    )

@pytest.fixture
def test_db():
    """Provide in-memory test database"""
    db = Database(":memory:")
    yield db
    # Cleanup handled by in-memory database

@pytest.fixture
def test_images():
    """Provide test images"""
    return {
        'clean_text': load_test_image('clean_text.jpg'),
        'noisy_text': load_test_image('noisy_text.jpg'),
        'pattern_template': load_test_image('pattern_template.jpg'),
        'pattern_match': load_test_image('pattern_match.jpg')
    }
```

### Continuous Integration

**CI Pipeline:**

1. **Linting**: flake8, pylint
2. **Type Checking**: mypy
3. **Unit Tests**: pytest với coverage report
4. **Integration Tests**: pytest integration suite
5. **Performance Tests**: pytest performance suite
6. **Coverage Report**: codecov

```yaml
# .github/workflows/ci.yml
name: CI

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Set up Python
        uses: actions/setup-python@v2
        with:
          python-version: 3.9
      
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install -r requirements-dev.txt
      
      - name: Lint
        run: |
          flake8 src tests
          pylint src
      
      - name: Type check
        run: mypy src
      
      - name: Unit tests
        run: pytest tests/unit -v --cov=src --cov-report=xml
      
      - name: Integration tests
        run: pytest tests/integration -v
      
      - name: Performance tests
        run: pytest tests/performance -v
      
      - name: Upload coverage
        uses: codecov/codecov-action@v2
```

---

Design document đã hoàn thành. Tài liệu này cung cấp:

1. ✅ **High-level architecture** với system components và phân lớp rõ ràng
2. ✅ **Database schema design** cho SQLite với optimization strategies
3. ✅ **Module design** chi tiết cho OCR Engine, Pattern Matcher, Camera Handler
4. ✅ **Threading architecture** để đảm bảo UI responsiveness và parallel processing
5. ✅ **Data flow diagrams** với performance budget breakdown
6. ✅ **API/Interface specifications** giữa các components
7. ✅ **Performance optimization strategies** để đạt < 1 second requirement
8. ✅ **Error handling** strategy với retry logic
9. ✅ **Testing strategy** với unit tests, integration tests, và performance tests

Hệ thống được thiết kế để đạt được:
- **Performance**: < 1000ms end-to-end (target < 800ms)
- **Reliability**: Graceful error handling và recovery
- **Maintainability**: Modular architecture, clear separation of concerns
- **Scalability**: Thread-safe design, concurrent processing

Bạn có muốn tôi bổ sung thêm phần nào hoặc điều chỉnh thiết kế không?

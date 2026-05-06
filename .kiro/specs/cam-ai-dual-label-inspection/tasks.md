# Kế hoạch Triển khai: Cam AI Dual-Camera Label Inspection System

## Tổng quan

Tài liệu này mô tả kế hoạch triển khai chi tiết cho hệ thống Cam AI Dual-Camera Label Inspection. Hệ thống được xây dựng bằng Python với kiến trúc 4 lớp (Presentation, Application, Processing, Data) và sử dụng threading để xử lý song song 2 camera nhằm đạt yêu cầu performance < 1 giây.

**Ngôn ngữ triển khai**: Python 3.9+

**Thư viện chính**:
- OpenCV: Image processing và pattern matching
- Tesseract/PaddleOCR: OCR engine
- SQLite3: Database
- Tkinter: GUI
- Threading: Concurrent processing

## Nhiệm vụ Triển khai

### 1. Thiết lập Cấu trúc Dự án và Dependencies

- [x] 1.1 Tạo cấu trúc thư mục dự án
  - Tạo các thư mục: `src/`, `tests/`, `config/`, `data/`, `logs/`, `templates/`
  - Tạo các package: `src/data_layer/`, `src/processing_layer/`, `src/application_layer/`, `src/presentation_layer/`
  - Tạo `__init__.py` files cho tất cả packages
  - _Yêu cầu: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 1.10_

- [x] 1.2 Tạo requirements.txt và cài đặt dependencies
  - Liệt kê tất cả dependencies: opencv-python, numpy, pytesseract, paddleocr, pillow
  - Thêm development dependencies: pytest, pytest-cov, flake8, mypy
  - Pin versions cho reproducibility
  - _Yêu cầu: 2.2, 3.2, 4.4, 7.1_

- [ ] 1.3 Tạo configuration file mẫu (config.json)
  - Định nghĩa default configuration cho cameras (resolution, fps, exposure, gain)
  - Định nghĩa OCR engine settings (engine type, thresholds)
  - Định nghĩa pattern matching settings (method, thresholds)
  - Định nghĩa system settings (timeout, log level, database path)
  - _Yêu cầu: 10.1, 10.2, 10.6_

### 2. Triển khai Data Layer (SQLite Database)

- [x] 2.1 Tạo database schema và initialization script
  - Viết SQL schema cho tables: `templates`, `scan_logs`, `system_metadata`, `performance_metrics`
  - Tạo indexes cho performance: `idx_templates_name`, `idx_scan_logs_timestamp`, `idx_scan_logs_result`
  - Thêm constraints và foreign keys
  - _Yêu cầu: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7_

- [x] 2.2 Triển khai Database class với connection pooling
  - Implement `Database.__init__()` với thread-safe lock
  - Implement `_init_database()` để tạo schema nếu chưa tồn tại
  - Implement `_optimize_database()` với WAL mode, synchronous=NORMAL, mmap
  - Implement `get_connection()` context manager với transaction support
  - _Yêu cầu: 1.6, 9.3_

- [ ] 2.3 Triển khai template CRUD operations
  - Implement `insert_template()` với validation
  - Implement `get_template()` với caching
  - Implement `update_template()` với optimistic locking
  - Implement `delete_template()` với cascade delete
  - Implement `list_templates()` với pagination
  - _Yêu cầu: 1.1, 1.4, 8.1, 8.2, 8.3, 8.4, 8.5_

- [ ] 2.4 Triển khai scan log operations
  - Implement `insert_scan_log()` với batch insert support
  - Implement `get_scan_logs()` với filtering (template_id, date range, result)
  - Implement `get_performance_metrics()` để query aggregated statistics
  - _Yêu cầu: 1.2, 1.5, 6.2, 6.7_

- [ ]* 2.5 Viết unit tests cho Database class
  - Test insert/get/update/delete operations
  - Test concurrent access với multiple threads
  - Test transaction rollback on errors
  - Test query performance với large datasets
  - _Yêu cầu: 1.6, 9.3_

### 3. Triển khai Processing Layer - Camera Handler

- [x] 3.1 Triển khai CameraConfig và CameraStatus dataclasses
  - Định nghĩa `CameraConfig` với fields: camera_id, resolution, fps, exposure, gain, auto_focus
  - Định nghĩa `CameraStatus` với fields: connected, last_capture_time, error_message, frame_count
  - _Yêu cầu: 4.4, 4.5_

- [x] 3.2 Triển khai CameraHandler class
  - Implement `__init__()` để khởi tạo camera với config
  - Implement `connect()` để kết nối camera device với error handling
  - Implement `disconnect()` để giải phóng resources
  - Implement `get_status()` để trả về camera status
  - _Yêu cầu: 4.1, 4.6, 9.1_

- [x] 3.3 Triển khai image capture functionality
  - Implement `capture()` để chụp frame từ camera (< 50ms)
  - Validate image dimensions và non-empty
  - Handle capture timeout và errors
  - Synchronize timestamps giữa 2 cameras
  - _Yêu cầu: 4.1, 4.2, 4.3, 4.7_

- [x] 3.4 Triển khai image preprocessing
  - Implement `preprocess()` với Gaussian blur cho noise reduction
  - Apply CLAHE (Contrast Limited Adaptive Histogram Equalization) cho contrast enhancement
  - Resize image nếu cần thiết
  - Optimize để đạt < 50ms processing time
  - _Yêu cầu: 2.4, 6.1_

- [ ]* 3.5 Viết unit tests cho CameraHandler
  - Test camera connection success/failure scenarios
  - Test capture returns valid image với correct dimensions
  - Test preprocessing reduces noise level
  - Test error handling khi camera disconnected
  - _Yêu cầu: 4.6, 9.1_

### 4. Triển khai Processing Layer - OCR Engine

- [x] 4.1 Triển khai OCR data structures
  - Định nghĩa `ROI` dataclass với x, y, width, height
  - Định nghĩa `TextRegion` dataclass với text, confidence, bbox
  - Định nghĩa `OCRResult` dataclass với full_text, regions, processing_time, success, error_message
  - _Yêu cầu: 2.1, 2.6_

- [x] 4.2 Triển khai OCREngine abstract base class
  - Định nghĩa abstract method `extract_text(image, roi)` với type hints
  - Định nghĩa abstract method `calculate_similarity(extracted, template)` sử dụng Levenshtein distance
  - _Yêu cầu: 2.1, 2.5_

- [x] 4.3 Triển khai TesseractOCR implementation
  - Implement `extract_text()` sử dụng pytesseract
  - Configure Tesseract với optimal parameters cho label recognition
  - Implement ROI-based extraction để tăng tốc
  - Optimize để đạt < 400ms processing time
  - _Yêu cầu: 2.1, 2.2, 2.3, 2.4_

- [x] 4.4 Triển khai PaddleOCR implementation
  - Implement `extract_text()` sử dụng PaddleOCR
  - Configure PaddleOCR với optimal parameters
  - Support multilingual text recognition
  - Optimize để đạt < 400ms processing time
  - _Yêu cầu: 2.1, 2.2, 2.3, 2.4_

- [x] 4.5 Triển khai text similarity calculation
  - Implement `calculate_similarity()` sử dụng normalized Levenshtein distance
  - Handle case-insensitive comparison
  - Handle whitespace normalization
  - Return similarity score 0.0-1.0
  - _Yêu cầu: 2.5_

- [ ]* 4.6 Viết unit tests cho OCR engines
  - Test Tesseract extract text từ clean images
  - Test PaddleOCR extract multilingual text
  - Test similarity calculation với various inputs
  - Test error handling với empty/invalid images
  - Test processing time < 400ms
  - _Yêu cầu: 2.3, 2.7_

### 5. Triển khai Processing Layer - Pattern Matcher

- [x] 5.1 Triển khai MatchResult dataclass
  - Định nghĩa fields: score, position, orientation, matched, processing_time, error_message
  - _Yêu cầu: 3.4, 3.6_

- [x] 5.2 Triển khai PatternMatcher class với basic matching
  - Implement `__init__()` với configurable OpenCV method (TM_CCOEFF_NORMED)
  - Implement `match()` sử dụng cv2.matchTemplate
  - Calculate match score và position
  - Apply threshold để determine matched status
  - Optimize để đạt < 300ms processing time
  - _Yêu cầu: 3.1, 3.2, 3.3, 3.4, 3.5_

- [x] 5.3 Triển khai multi-scale matching
  - Implement `multi_scale_match()` để handle size variations
  - Test pattern ở multiple scales (e.g., 0.8, 1.0, 1.2)
  - Return best match across all scales
  - _Yêu cầu: 3.1, 3.2, 3.3_

- [x] 5.4 Triển khai orientation detection
  - Implement `detect_orientation()` để phát hiện rotation angle
  - Sử dụng feature matching hoặc Hough transform
  - _Yêu cầu: 3.6_

- [ ]* 5.5 Viết unit tests cho PatternMatcher
  - Test exact match returns score > 0.95
  - Test match với noisy image
  - Test no match với completely different image
  - Test multi-scale matching với scaled images
  - Test processing time < 300ms
  - _Yêu cầu: 3.3, 3.7_

### 6. Triển khai Application Layer - Configuration Manager

- [ ] 6.1 Triển khai SystemConfig dataclass
  - Định nghĩa fields cho camera configs, OCR settings, pattern matching settings
  - Định nghĩa fields cho system settings (timeout, log level, database path)
  - _Yêu cầu: 10.2_

- [ ] 6.2 Triển khai ConfigurationManager class
  - Implement `__init__()` để load config từ file
  - Implement `_load_config()` với JSON parsing
  - Implement `_get_default_config()` với sensible defaults
  - Implement `save_config()` để persist changes
  - _Yêu cầu: 10.1, 10.6_

- [ ] 6.3 Triển khai configuration validation
  - Implement `validate_config()` để check valid values
  - Validate camera IDs, resolutions, thresholds
  - Return validation errors với descriptive messages
  - _Yêu cầu: 10.3, 8.6_

- [ ] 6.4 Triển khai runtime configuration updates
  - Implement `update_config()` với validation
  - Support hot-reload cho non-critical parameters
  - _Yêu cầu: 10.4, 10.5_

- [ ]* 6.5 Viết unit tests cho ConfigurationManager
  - Test load config từ file
  - Test default config khi file không tồn tại
  - Test validation rejects invalid values
  - Test save config persists changes
  - _Yêu cầu: 10.1, 10.3, 10.6_

### 7. Triển khai Application Layer - Template Manager

- [x] 7.1 Triển khai Template dataclass
  - Định nghĩa fields: template_id, name, image paths, expected texts, ROIs, thresholds, timestamps
  - Implement `from_db_row()` class method để convert từ database row
  - _Yêu cầu: 1.1, 8.1_

- [x] 7.2 Triển khai TemplateManager class
  - Implement `__init__()` với database reference
  - Implement `_save_template_image()` helper để save images to disk
  - _Yêu cầu: 8.1_

- [x] 7.3 Triển khai template creation
  - Implement `create_template()` để tạo template từ reference images
  - Extract OCR text từ reference images
  - Save images to template directory
  - Insert template record vào database
  - _Yêu cầu: 8.1, 8.2, 8.6_

- [ ] 7.4 Triển khai template CRUD operations
  - Implement `update_template()` để modify existing template
  - Implement `delete_template()` với cleanup của image files
  - Implement `get_template()` để retrieve by ID
  - Implement `list_templates()` để list all templates
  - _Yêu cầu: 8.3, 8.4, 8.5_

- [ ] 7.5 Triển khai template import/export
  - Implement `export_template()` để export ra JSON file
  - Implement `import_template()` để import từ JSON file
  - Include image data trong export (base64 encoding)
  - _Yêu cầu: 8.7_

- [ ]* 7.6 Viết unit tests cho TemplateManager
  - Test create template từ images
  - Test update/delete operations
  - Test import/export functionality
  - Test validation rejects invalid templates
  - _Yêu cầu: 8.6_

### 8. Triển khai Application Layer - Inspection Controller

- [x] 8.1 Triển khai result data structures
  - Định nghĩa `CameraResult` dataclass với OCR result, pattern result, similarity scores, OK/NG status
  - Định nghĩa `InspectionResult` dataclass với upper/lower results, final result, processing time, failure reasons
  - _Yêu cầu: 5.3, 5.4_

- [x] 8.2 Triển khai InspectionController initialization
  - Implement `__init__()` để khởi tạo cameras, OCR engine, pattern matcher
  - Setup ThreadPoolExecutor với 4 workers
  - Setup logging
  - _Yêu cầu: 6.4_

- [x] 8.3 Triển khai single camera processing
  - Implement `_process_camera()` để xử lý một camera
  - Capture và preprocess image
  - Parallel execution của OCR và pattern matching
  - Calculate similarity scores
  - Determine OK/NG status
  - Target < 750ms processing time
  - _Yêu cầu: 2.1, 2.5, 3.1, 4.2, 6.1, 6.3_

- [x] 8.4 Triển khai dual-result logic
  - Implement `_apply_dual_logic()` để combine results từ 2 cameras
  - Apply AND logic: Final OK chỉ khi cả 2 cameras OK
  - Generate failure reasons khi NG
  - _Yêu cầu: 5.1, 5.2, 5.3, 5.4, 5.5_

- [x] 8.5 Triển khai main inspection workflow
  - Implement `start_inspection()` orchestrating toàn bộ workflow
  - Load template từ database
  - Parallel processing của 2 cameras
  - Apply dual-result logic
  - Save scan log to database
  - Return final result
  - Target < 1000ms end-to-end
  - _Yêu cầu: 4.1, 5.6, 6.1, 6.2, 6.3, 6.5_

- [x] 8.6 Triển khai performance monitoring
  - Implement `_save_scan_log()` để record detailed metrics
  - Log performance warning nếu > 1000ms
  - Update performance_metrics table
  - _Yêu cầu: 6.2, 6.5, 6.6, 6.7_

- [ ]* 8.7 Viết unit tests cho dual-result logic
  - Test both cameras OK returns OK
  - Test upper NG returns NG với failure reason
  - Test lower NG returns NG với failure reason
  - Test both NG returns NG với 2 failure reasons
  - _Yêu cầu: 5.1, 5.2, 5.3, 5.4_

- [ ]* 8.8 Viết integration tests cho inspection workflow
  - Test full inspection cycle từ trigger đến result
  - Test template creation và usage trong inspection
  - Test camera failure recovery
  - Test processing time < 1000ms
  - Test concurrent inspections
  - _Yêu cầu: 6.1, 6.4, 9.1, 9.6_

### 9. Triển khai Error Handling và Logging

- [ ] 9.1 Định nghĩa exception hierarchy
  - Tạo `InspectionError` base exception
  - Tạo specific exceptions: `CameraError`, `ProcessingError`, `DatabaseError`, `ConfigurationError`
  - _Yêu cầu: 9.1, 9.2, 9.3_

- [ ] 9.2 Triển khai retry decorator
  - Implement `retry_on_error()` decorator với configurable retries, delay, backoff
  - Apply cho database operations và I/O operations
  - _Yêu cầu: 9.3_

- [ ] 9.3 Triển khai error handling trong các modules
  - Add try-catch blocks với specific exception handling
  - Implement graceful degradation strategies
  - Log errors với full context
  - _Yêu cầu: 2.7, 3.7, 9.1, 9.2, 9.3, 9.7_

- [ ] 9.4 Setup logging system
  - Implement `setup_logging()` với RotatingFileHandler
  - Configure log format với timestamp, level, filename, line number
  - Configure log rotation (10MB per file, keep 5 files)
  - Support configurable log levels
  - _Yêu cầu: 9.4, 9.5, 9.6_

- [ ] 9.5 Triển khai structured logging
  - Implement `log_inspection_result()` với structured data
  - Log performance metrics
  - Log error details với stack traces
  - _Yêu cầu: 9.5_

- [ ]* 9.6 Viết unit tests cho error handling
  - Test retry logic với transient errors
  - Test error propagation và logging
  - Test graceful degradation scenarios
  - _Yêu cầu: 9.3, 9.7_

### 10. Triển khai Presentation Layer - Tkinter UI

- [x] 10.1 Thiết kế UI layout và structure
  - Tạo main window với title và icon
  - Layout với 3 panels: camera preview (left), control panel (center), results panel (right)
  - _Yêu cầu: 7.1, 7.2_

- [x] 10.2 Triển khai camera preview panels
  - Implement live preview cho Upper Camera
  - Implement live preview cho Lower Camera
  - Update preview frames mỗi 100ms
  - Display camera status indicators
  - _Yêu cầu: 7.1_

- [ ] 10.3 Triển khai control panel
  - Add template selection dropdown
  - Add manual trigger button
  - Add system configuration button
  - Add template management button
  - _Yêu cầu: 7.4, 7.9_

- [ ] 10.4 Triển khai results display panel
  - Display current inspection result (OK/NG) với color coding
  - Display individual camera results
  - Display OCR similarity scores
  - Display pattern match scores
  - Display processing time
  - Display failure reasons nếu NG
  - _Yêu cầu: 7.2, 7.3, 7.5_

- [~] 10.5 Triển khai template management dialog - **PARTIAL - BUGGY** 🔴
  - ✅ Create dialog để add new template (700+ lines code complete)
  - ✅ Create dialog để edit existing template
  - ✅ Create dialog để delete template
  - ✅ Display template list với preview images
  - 🔴 **BUG 1 (HIGHEST)**: Canvas widget lifecycle error
    - Error: `ValueError: Canvas widget is invalid or destroyed`
    - Location: ROISelector.__init__() when binding mouse events
    - Impact: Cannot select ROIs - BLOCKING template creation
  - 🔴 **BUG 2 (HIGH)**: ROI state conflict (overlap drawing)
    - Symptom: Vẽ ROI không nhận ngay, chỉ khi chuyển nút mới hiện
    - Root Cause: unbind() và reset state logic bị lỗi
    - Impact: ROI selection workflow broken
  - 🟡 **BUG 3 (MEDIUM)**: OCR incomplete text extraction
    - Symptom: OCR chưa bắt hết 100% chữ dù vẽ ROI chuẩn
    - Root Cause: Tesseract `--psm 7` không phù hợp hoặc preprocessing cần điều chỉnh
    - Impact: Template text không chính xác
  - **STATUS**: MUST FIX 3 BUGS BEFORE CONTINUING
  - _Yêu cầu: 7.4_

- [ ] 10.6 Triển khai system configuration dialog
  - Create dialog để configure camera settings
  - Create dialog để configure OCR engine selection
  - Create dialog để configure match thresholds
  - Validate inputs trước khi apply
  - _Yêu cầu: 7.6_

- [ ] 10.7 Triển khai scan history viewer
  - Display scan history table với filtering
  - Support filter by date range, template, result
  - Support search functionality
  - Display detailed view khi click on scan record
  - _Yêu cầu: 7.7_

- [ ] 10.8 Triển khai UI threading và responsiveness
  - Run inspection trong background thread
  - Update UI từ worker thread sử dụng queue
  - Ensure UI updates within 100ms
  - Prevent UI freeze during processing
  - _Yêu cầu: 7.8_

- [ ] 10.9 Triển khai error notifications
  - Display error messages trong status bar
  - Show popup dialogs cho critical errors
  - Display system status notifications
  - _Yêu cầu: 7.10, 9.7_

- [ ]* 10.10 Viết integration tests cho UI
  - Test UI initialization
  - Test button clicks trigger correct actions
  - Test UI updates after inspection
  - Test error notifications display correctly
  - _Yêu cầu: 7.8, 7.10_

### 11. System Integration và Final Testing

- [ ] 11.1 Tích hợp tất cả components
  - Wire InspectionController với UI
  - Wire TemplateManager với UI
  - Wire ConfigurationManager với UI
  - Ensure proper initialization order
  - _Yêu cầu: 6.4, 7.1, 7.4, 7.6_

- [ ] 11.2 Triển khai main application entry point
  - Create `main.py` với argument parsing
  - Initialize logging system
  - Load configuration
  - Initialize database
  - Start UI main loop
  - Handle graceful shutdown
  - _Yêu cầu: 9.4, 10.1_

- [ ] 11.3 Checkpoint - Đảm bảo tất cả tests pass
  - Chạy tất cả unit tests và đảm bảo pass
  - Chạy tất cả integration tests và đảm bảo pass
  - Kiểm tra code coverage > 80%
  - Hỏi user nếu có vấn đề phát sinh

- [ ]* 11.4 Viết performance tests
  - Test end-to-end processing time < 1000ms
  - Test average processing time < 800ms
  - Test concurrent inspections performance
  - Test database insert performance < 50ms
  - _Yêu cầu: 6.1, 6.6_

- [ ]* 11.5 Viết end-to-end integration tests
  - Test complete workflow từ UI trigger đến result display
  - Test template creation workflow
  - Test configuration change workflow
  - Test error recovery scenarios
  - _Yêu cầu: 6.1, 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.7, 10.1, 10.2, 10.3, 10.4, 10.5, 10.6_

- [ ] 11.6 Tạo documentation
  - Viết README.md với installation instructions
  - Viết USER_GUIDE.md với usage instructions
  - Viết API documentation cho các modules
  - Tạo example templates và configuration files
  - _Yêu cầu: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 8.7, 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7_

- [ ] 11.7 Final checkpoint - Kiểm tra toàn bộ hệ thống
  - Verify tất cả requirements được implement
  - Verify performance targets được đạt
  - Verify error handling hoạt động correctly
  - Verify UI responsive và user-friendly
  - Hỏi user nếu cần adjustments

## Ghi chú

- Các tasks được đánh dấu `*` là optional và có thể bỏ qua để tăng tốc độ phát triển MVP
- Mỗi task tham chiếu đến các requirements cụ thể để đảm bảo traceability
- Các checkpoint tasks đảm bảo validation từng bước
- Unit tests và integration tests validate tính đúng đắn của implementation
- Performance tests đảm bảo đáp ứng yêu cầu < 1 giây

## Performance Targets

- **End-to-end processing**: < 1000ms (target < 800ms)
- **Camera capture**: < 50ms per camera
- **Image preprocessing**: < 50ms per image
- **OCR processing**: < 400ms per image
- **Pattern matching**: < 300ms per image
- **Dual-result logic**: < 10ms
- **Database operations**: < 50ms per operation
- **UI update**: < 100ms

## Testing Strategy

Hệ thống sử dụng **example-based testing** với unit tests và integration tests:

- **Unit Tests**: Verify specific examples, edge cases, error conditions cho từng module
- **Integration Tests**: Verify end-to-end workflows và component interactions
- **Performance Tests**: Verify performance requirements được đáp ứng

**Lưu ý**: Property-based testing (PBT) không áp dụng cho hệ thống này vì đây là I/O-bound system với external dependencies (cameras, OCR libraries).

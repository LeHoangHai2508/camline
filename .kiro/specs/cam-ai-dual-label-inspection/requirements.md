# Requirements Document

## Introduction

Hệ thống Cam AI Dual-Camera Label Inspection là một hệ thống kiểm tra nhãn tự động sử dụng 2 camera (Upper và Lower) để chụp ảnh sản phẩm trên dây chuyền sản xuất. Hệ thống thực hiện OCR và Pattern Matching để so sánh với template được lưu trong SQLite database. Thời gian xử lý end-to-end phải dưới 1 giây. Logic cốt lõi: Kết quả cuối cùng là OK chỉ khi (Camera 1 == OK) AND (Camera 2 == OK).

## Glossary

- **Inspection_System**: Hệ thống kiểm tra nhãn tự động sử dụng 2 camera
- **Upper_Camera**: Camera phía trên để chụp mặt trên của sản phẩm
- **Lower_Camera**: Camera phía dưới để chụp mặt dưới của sản phẩm
- **OCR_Engine**: Module thực hiện nhận dạng ký tự quang học (Tesseract/PaddleOCR)
- **Pattern_Matcher**: Module thực hiện so khớp mẫu hình ảnh
- **Template_Database**: SQLite database lưu trữ template cấu hình
- **Scan_Log**: Bản ghi lưu trữ kết quả kiểm tra
- **UI_Module**: Giao diện người dùng Tkinter
- **Processing_Pipeline**: Quy trình xử lý từ capture đến kết quả cuối cùng
- **Inspection_Result**: Kết quả kiểm tra (OK hoặc NG)
- **Template_Config**: Cấu hình template cho việc so sánh
- **Image_Capture**: Hình ảnh được chụp từ camera
- **Dual_Result_Logic**: Logic kết hợp kết quả từ 2 camera

## Requirements

### Requirement 1: Database Schema và Template Storage

**User Story:** Là một kỹ sư hệ thống, tôi muốn có database schema để lưu trữ template config, scan logs và metadata, để hệ thống có thể quản lý dữ liệu một cách có tổ chức.

#### Acceptance Criteria

1. THE Template_Database SHALL store template configurations with fields for template_id, template_name, image_path, ocr_text, pattern_data, and creation_timestamp
2. THE Template_Database SHALL store scan logs with fields for scan_id, timestamp, camera_id, template_id, ocr_result, pattern_match_result, inspection_result, and processing_time
3. THE Template_Database SHALL store metadata with fields for system_config, camera_settings, and performance_metrics
4. WHEN a new template is added, THE Template_Database SHALL assign a unique template_id
5. WHEN a scan is completed, THE Template_Database SHALL record the scan log with all relevant data within 50ms
6. THE Template_Database SHALL support concurrent read operations for template retrieval
7. THE Template_Database SHALL maintain referential integrity between scan logs and templates

### Requirement 2: OCR Processing

**User Story:** Là một operator, tôi muốn hệ thống nhận dạng text trên nhãn sản phẩm, để có thể so sánh với template đã lưu.

#### Acceptance Criteria

1. WHEN an Image_Capture is provided, THE OCR_Engine SHALL extract text content from the image
2. THE OCR_Engine SHALL support both Tesseract and PaddleOCR as configurable backends
3. WHEN OCR processing is performed, THE OCR_Engine SHALL complete within 400ms per image
4. THE OCR_Engine SHALL preprocess images with noise reduction and contrast enhancement before text extraction
5. WHEN extracted text is compared with template text, THE OCR_Engine SHALL calculate similarity score using normalized edit distance
6. THE OCR_Engine SHALL return confidence score for each extracted text region
7. IF OCR processing fails, THEN THE OCR_Engine SHALL return an error code and log the failure

### Requirement 3: Pattern Matching

**User Story:** Là một quality engineer, tôi muốn hệ thống so khớp pattern hình ảnh với template, để phát hiện lỗi về vị trí, hình dạng hoặc màu sắc của nhãn.

#### Acceptance Criteria

1. WHEN an Image_Capture is provided, THE Pattern_Matcher SHALL compare the image against stored template patterns
2. THE Pattern_Matcher SHALL use OpenCV template matching algorithms (TM_CCOEFF_NORMED or TM_CCORR_NORMED)
3. WHEN pattern matching is performed, THE Pattern_Matcher SHALL complete within 300ms per image
4. THE Pattern_Matcher SHALL calculate match score as a percentage (0-100%)
5. THE Pattern_Matcher SHALL support configurable match threshold (default 85%)
6. THE Pattern_Matcher SHALL detect pattern position and orientation in the captured image
7. IF pattern match score is below threshold, THEN THE Pattern_Matcher SHALL return NG result with mismatch details

### Requirement 4: Dual-Camera Image Capture

**User Story:** Là một production line operator, tôi muốn hệ thống chụp ảnh từ cả 2 camera đồng thời, để kiểm tra cả 2 mặt của sản phẩm một cách hiệu quả.

#### Acceptance Criteria

1. THE Inspection_System SHALL capture images from Upper_Camera and Lower_Camera simultaneously
2. WHEN a capture trigger is received, THE Inspection_System SHALL complete image capture from both cameras within 200ms
3. THE Inspection_System SHALL validate that both Image_Capture instances are non-empty and have valid dimensions
4. THE Inspection_System SHALL support configurable camera resolution (default 1920x1080)
5. THE Inspection_System SHALL support configurable camera exposure and gain settings
6. IF either camera fails to capture, THEN THE Inspection_System SHALL log the error and return NG result
7. THE Inspection_System SHALL synchronize timestamps between Upper_Camera and Lower_Camera captures

### Requirement 5: Dual-Result Logic

**User Story:** Là một quality manager, tôi muốn kết quả cuối cùng chỉ là OK khi cả 2 camera đều cho kết quả OK, để đảm bảo chất lượng kiểm tra nghiêm ngặt.

#### Acceptance Criteria

1. THE Dual_Result_Logic SHALL evaluate final Inspection_Result as OK only when both Upper_Camera result is OK AND Lower_Camera result is OK
2. IF either Upper_Camera result is NG OR Lower_Camera result is NG, THEN THE Dual_Result_Logic SHALL set final Inspection_Result to NG
3. THE Dual_Result_Logic SHALL record individual camera results separately in Scan_Log
4. THE Dual_Result_Logic SHALL record the final combined Inspection_Result in Scan_Log
5. THE Dual_Result_Logic SHALL include failure reason when Inspection_Result is NG
6. THE Dual_Result_Logic SHALL complete logic evaluation within 10ms

### Requirement 6: End-to-End Performance

**User Story:** Là một production manager, tôi muốn thời gian xử lý end-to-end dưới 1 giây, để không làm chậm dây chuyền sản xuất.

#### Acceptance Criteria

1. THE Processing_Pipeline SHALL complete end-to-end processing from image capture to final result within 1000ms
2. THE Processing_Pipeline SHALL measure and log processing time for each stage (capture, OCR, pattern matching, result logic)
3. THE Processing_Pipeline SHALL execute OCR and Pattern Matching in parallel for both cameras to optimize performance
4. THE Processing_Pipeline SHALL use multi-threading for concurrent camera processing
5. IF processing time exceeds 1000ms, THEN THE Processing_Pipeline SHALL log a performance warning
6. THE Processing_Pipeline SHALL maintain average processing time below 800ms under normal conditions
7. THE Processing_Pipeline SHALL support performance monitoring with min, max, and average processing time metrics

### Requirement 7: Tkinter User Interface

**User Story:** Là một operator, tôi muốn có giao diện đồ họa để xem kết quả kiểm tra, cấu hình hệ thống và quản lý template, để dễ dàng vận hành hệ thống.

#### Acceptance Criteria

1. THE UI_Module SHALL display live preview from Upper_Camera and Lower_Camera
2. THE UI_Module SHALL display current Inspection_Result with OK/NG status in real-time
3. THE UI_Module SHALL display individual camera results and final combined result
4. THE UI_Module SHALL provide template management interface for adding, editing, and deleting templates
5. THE UI_Module SHALL display processing time for each inspection cycle
6. THE UI_Module SHALL provide system configuration interface for camera settings, OCR engine selection, and match thresholds
7. THE UI_Module SHALL display scan history with filtering and search capabilities
8. THE UI_Module SHALL update display within 100ms after receiving new inspection results
9. THE UI_Module SHALL provide manual trigger button for inspection
10. THE UI_Module SHALL display error messages and system status notifications

### Requirement 8: Template Management

**User Story:** Là một setup engineer, tôi muốn tạo và quản lý template cho các loại sản phẩm khác nhau, để hệ thống có thể kiểm tra nhiều loại nhãn.

#### Acceptance Criteria

1. THE Inspection_System SHALL allow users to create new Template_Config by capturing reference images
2. WHEN creating a template, THE Inspection_System SHALL extract OCR text and pattern data from reference images
3. THE Inspection_System SHALL allow users to edit Template_Config including expected text, match thresholds, and ROI regions
4. THE Inspection_System SHALL allow users to delete Template_Config from Template_Database
5. THE Inspection_System SHALL allow users to select active Template_Config for current inspection
6. THE Inspection_System SHALL validate Template_Config before saving to ensure all required fields are present
7. THE Inspection_System SHALL support importing and exporting Template_Config as JSON files

### Requirement 9: Error Handling và Logging

**User Story:** Là một maintenance engineer, tôi muốn hệ thống ghi log chi tiết và xử lý lỗi một cách graceful, để dễ dàng troubleshoot khi có vấn đề.

#### Acceptance Criteria

1. IF camera connection fails, THEN THE Inspection_System SHALL log the error with camera_id and timestamp
2. IF OCR processing fails, THEN THE Inspection_System SHALL log the error with image_id and failure reason
3. IF database operation fails, THEN THE Inspection_System SHALL log the error and retry up to 3 times
4. THE Inspection_System SHALL maintain application log file with rotation policy (max 10MB per file, keep 5 files)
5. THE Inspection_System SHALL log all inspection results with timestamp, camera_id, and processing metrics
6. THE Inspection_System SHALL provide log level configuration (DEBUG, INFO, WARNING, ERROR)
7. IF a critical error occurs, THEN THE Inspection_System SHALL display error notification in UI_Module and continue operation if possible

### Requirement 10: System Configuration

**User Story:** Là một system administrator, tôi muốn cấu hình các thông số hệ thống, để tối ưu hóa hiệu suất cho môi trường sản xuất cụ thể.

#### Acceptance Criteria

1. THE Inspection_System SHALL load configuration from config file at startup
2. THE Inspection_System SHALL support configurable parameters including camera_resolution, ocr_engine, match_threshold, and processing_timeout
3. WHEN configuration is changed, THE Inspection_System SHALL validate new values before applying
4. THE Inspection_System SHALL allow runtime configuration changes without system restart for non-critical parameters
5. THE Inspection_System SHALL save configuration changes to config file
6. THE Inspection_System SHALL provide default configuration values if config file is missing
7. THE Inspection_System SHALL support configuration profiles for different product types

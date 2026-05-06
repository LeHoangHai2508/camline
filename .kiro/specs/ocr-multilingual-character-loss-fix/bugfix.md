# Bugfix Requirements Document

## Introduction

Hệ thống OCR đa ngôn ngữ hiện tại đã đạt mốc 1.500 ký tự được trích xuất thành công, nhưng vẫn còn một số ký tự tiếng Trung (Chinese Simplified) và tiếng Nga (Russian Cyrillic) bị mất hoặc hiển thị sai trong kết quả cuối cùng. Bug này ảnh hưởng đến độ chính xác của hệ thống kiểm tra nhãn mác đa ngôn ngữ, đặc biệt là với các sản phẩm có chữ Hán phức tạp.

Phân tích ban đầu cho thấy nguyên nhân chính nằm ở ba điểm:
1. **Image Processor**: Mức upscale 2x hiện tại chưa đủ để làm rõ các nét chữ Hán phức tạp
2. **OCR Engine**: Xung đột giữa model tiếng Trung và tiếng Nga trong EasyOCR khi load đồng thời
3. **Data Manager**: Ngưỡng confidence quá cao (0.8) có thể lọc bỏ các ký tự có độ tin cậy thấp

## Bug Analysis

### Current Behavior (Defect)

**1. Image Preprocessing Issues**

1.1 WHEN xử lý vùng ROI chứa ký tự tiếng Trung phức tạp (nhiều nét) THEN hệ thống upscale chỉ 2x với CLAHE clipLimit=2.0, dẫn đến các nét chữ vẫn còn mờ và khó phân biệt

1.2 WHEN ảnh sau preprocessing được đưa vào OCR THEN các ký tự tiếng Trung có nhiều nét bị nhận dạng sai hoặc bỏ qua do độ phân giải chưa đủ cao

**2. OCR Engine Language Conflict**

1.3 WHEN EasyOCR được khởi tạo với danh sách ngôn ngữ ['ch_sim', 'en', 'ru'] THEN xảy ra xung đột giữa model tiếng Trung và tiếng Nga, dẫn đến một số ký tự bị nhận dạng sai

1.4 WHEN HybridOCR fallback từ Tesseract sang EasyOCR THEN logic mapping ngôn ngữ không tuân thủ quy tắc tương thích của EasyOCR (Chinese MUST be paired with English only)

1.5 WHEN OCR engine trả về kết quả với confidence thấp cho các ký tự khó THEN các ký tự này có thể bị bỏ qua trong quá trình xử lý

**3. Data Manager Filtering Issues**

1.6 WHEN DataManager xử lý kết quả OCR với ngưỡng confidence_threshold = 0.8 THEN các ký tự tiếng Trung/Nga có confidence từ 0.4-0.8 bị đánh giá là "CHƯA CHẮC CHẮN" và có thể bị lọc bỏ

1.7 WHEN hàm clean_text() xử lý văn bản Unicode THEN có thể vô tình loại bỏ các ký tự CJK hoặc Cyrillic hợp lệ do logic phát hiện "isolated single characters"

1.8 WHEN kết quả được hiển thị trên giao diện THEN font chữ có thể không hỗ trợ đầy đủ Unicode, dẫn đến hiển thị sai ký tự

### Expected Behavior (Correct)

**1. Enhanced Image Preprocessing**

2.1 WHEN xử lý vùng ROI chứa ký tự tiếng Trung THEN hệ thống SHALL sử dụng hàm `preprocess_for_ocr_aggressive` với upscale 3x (fx=3.0, fy=3.0) và CLAHE clipLimit=3.0

2.2 WHEN ảnh được upscale 3x THEN kích thước ảnh sau xử lý SHALL được log ra console để xác nhận (ví dụ: 200x100 → 600x300)

2.3 WHEN preprocessing hoàn tất THEN các nét chữ Hán phức tạp SHALL rõ ràng và có độ tương phản cao, phù hợp cho OCR

**2. Fixed OCR Engine Language Loading**

2.4 WHEN phát hiện ngôn ngữ tiếng Trung (ch_sim) trong cấu hình THEN EasyOCR SHALL chỉ được khởi tạo với danh sách ngôn ngữ ['ch_sim', 'en'] để tránh xung đột với model tiếng Nga

2.5 WHEN không có tiếng Trung trong cấu hình THEN EasyOCR SHALL có thể kết hợp tiếng Nga với tiếng Anh: ['en', 'ru']

2.6 WHEN HybridOCR thực hiện mapping ngôn ngữ THEN hàm `_map_lang_to_easy()` SHALL tuân thủ quy tắc: nếu có Chinese thì return ['ch_sim', 'en'], bỏ qua các ngôn ngữ khác

2.7 WHEN OCR engine trả về kết quả THEN tất cả các text regions SHALL được giữ lại, kể cả những vùng có confidence thấp, để Data Manager xử lý sau

**3. Relaxed Data Manager Filtering**

2.8 WHEN DataManager đánh giá chất lượng OCR THEN ngưỡng confidence_threshold SHALL tạm thời được hạ xuống 0.4 để kiểm tra xem các ký tự bị mất có xuất hiện lại không

2.9 WHEN hàm clean_text() xử lý văn bản THEN logic loại bỏ "isolated single characters" SHALL được bỏ qua đối với ký tự CJK và Cyrillic (giữ nguyên logic hiện tại: `_contains_cjk_or_cyrillic()`)

2.10 WHEN kết quả được chuẩn bị để hiển thị THEN hệ thống SHALL log cảnh báo nếu phát hiện ký tự Unicode không thuộc phạm vi Latin/CJK/Cyrillic cơ bản

**4. Verification and Reporting**

2.11 WHEN xử lý Mặt 2 (Verso) của nhãn mác THEN hệ thống SHALL in ra console đầy đủ: (1) kích thước ảnh sau upscale, (2) văn bản trích xuất, (3) confidence score trung bình, (4) số lượng regions

2.12 WHEN phát hiện ký tự bị mất hoặc sai THEN hệ thống SHALL báo cáo chi tiết: ký tự nào, confidence bao nhiêu, thuộc region nào

### Unchanged Behavior (Regression Prevention)

**1. Preserve Existing OCR Pipeline**

3.1 WHEN xử lý ảnh không chứa tiếng Trung THEN hệ thống SHALL CONTINUE TO sử dụng `preprocess_for_ocr()` tiêu chuẩn với upscale 2x

3.2 WHEN Tesseract được sử dụng làm primary engine THEN logic PSM comparison (PSM 3 vs PSM 6) SHALL CONTINUE TO hoạt động như hiện tại

3.3 WHEN HybridOCR fallback từ Tesseract sang EasyOCR THEN điều kiện fallback (confidence < 60%, garbage detection) SHALL CONTINUE TO được áp dụng

**2. Preserve Data Manager Logic**

3.4 WHEN DataManager xử lý văn bản tiếng Anh đơn thuần THEN ngưỡng confidence 0.8 và logic clean_text() hiện tại SHALL CONTINUE TO hoạt động bình thường

3.5 WHEN đánh giá dual-side inspection THEN quy tắc "cả hai mặt phải ĐẠT" SHALL CONTINUE TO được áp dụng

3.6 WHEN tính toán similarity với template THEN Levenshtein distance normalization SHALL CONTINUE TO hoạt động như hiện tại

**3. Preserve Performance Targets**

3.7 WHEN xử lý một ROI THEN tổng thời gian (preprocessing + OCR + post-processing) SHALL CONTINUE TO < 1 giây, kể cả khi sử dụng upscale 3x

3.8 WHEN lưu debug images THEN hệ thống SHALL CONTINUE TO lưu vào `temp/debug_ocr/` với timestamp

**4. Preserve Error Handling**

3.9 WHEN gặp lỗi trong quá trình preprocessing hoặc OCR THEN hệ thống SHALL CONTINUE TO trả về OCRResult với success=False và error_message chi tiết

3.10 WHEN image validation thất bại THEN hệ thống SHALL CONTINUE TO trả về status "KHÔNG ĐẠT" với needs_retry=True

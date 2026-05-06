# OCR Multilingual Character Loss Fix - Design Document

## Overview

Hệ thống OCR đa ngôn ngữ hiện tại đã đạt 1.500 ký tự được trích xuất thành công, nhưng vẫn còn một số ký tự tiếng Trung (Chinese Simplified) và tiếng Nga (Russian Cyrillic) bị mất hoặc hiển thị sai. Bug này ảnh hưởng đến độ chính xác của hệ thống kiểm tra nhãn mác đa ngôn ngữ.

Phân tích cho thấy ba nguyên nhân chính:
1. **Image Processor**: Upscale 2x chưa đủ cho ký tự Hán phức tạp → cần 3x với CLAHE mạnh hơn
2. **OCR Engine**: Xung đột model tiếng Trung + tiếng Nga trong EasyOCR → cần tách riêng
3. **Data Manager**: Ngưỡng confidence 0.8 quá cao → lọc bỏ ký tự có độ tin cậy 0.4-0.8

Chiến lược sửa lỗi:
- Triển khai `preprocess_for_ocr_aggressive()` với upscale 3x cho vùng có tiếng Trung
- Sửa logic `_map_lang_to_easy()` để tuân thủ quy tắc tương thích EasyOCR
- Hạ ngưỡng confidence xuống 0.4 tạm thời để kiểm tra
- Bảo vệ ký tự CJK/Cyrillic trong `clean_text()`

## Glossary

- **Bug_Condition (C)**: Điều kiện kích hoạt bug - khi ký tự tiếng Trung/Nga bị mất trong kết quả OCR cuối cùng
- **Property (P)**: Hành vi mong muốn - tất cả ký tự tiếng Trung/Nga phải được trích xuất và hiển thị đúng
- **Preservation**: Các hành vi hiện tại phải được giữ nguyên - xử lý tiếng Anh, performance < 1s, error handling
- **preprocess_for_ocr_aggressive**: Hàm tiền xử lý mạnh mẽ với upscale 3x và CLAHE clipLimit=3.0
- **_map_lang_to_easy()**: Hàm mapping ngôn ngữ từ Tesseract sang EasyOCR trong HybridOCR
- **confidence_threshold**: Ngưỡng độ tin cậy OCR (hiện tại 0.8, sẽ hạ xuống 0.4)
- **clean_text()**: Hàm làm sạch văn bản trong DataManager, có logic loại bỏ ký tự đơn lẻ
- **CJK**: Chinese-Japanese-Korean characters (ký tự Hán, Nhật, Hàn)
- **Cyrillic**: Bảng chữ cái Nga (Russian alphabet)
- **EasyOCR Language Compatibility**: Quy tắc tương thích ngôn ngữ của EasyOCR - Chinese MUST be paired with English only

## Bug Details

### Bug Condition

Bug xảy ra khi hệ thống xử lý nhãn mác có chứa ký tự tiếng Trung (Chinese Simplified) hoặc tiếng Nga (Russian Cyrillic). Các ký tự này bị mất hoặc hiển thị sai trong kết quả cuối cùng, mặc dù OCR engine có thể đã phát hiện chúng với confidence thấp.

**Formal Specification:**
```
FUNCTION isBugCondition(input)
  INPUT: input of type {image: np.ndarray, expected_languages: List[str]}
  OUTPUT: boolean
  
  RETURN (input.expected_languages CONTAINS 'chi_sim' OR input.expected_languages CONTAINS 'rus')
         AND (OCR_result.full_text MISSING some_characters FROM ground_truth)
         AND (some_characters ARE CJK OR Cyrillic)
END FUNCTION
```

### Examples

**Example 1: Ký tự tiếng Trung bị mất**
- Input: Nhãn mác có chữ "运动鞋" (giày thể thao)
- Expected: "运动鞋" được trích xuất đầy đủ
- Actual: "运鞋" (thiếu ký tự "动")
- Root Cause: Upscale 2x không đủ để làm rõ nét chữ "动" (11 nét)

**Example 2: Ký tự tiếng Nga bị nhận dạng sai**
- Input: Nhãn mác có chữ "РАЗМЕР" (kích thước)
- Expected: "РАЗМЕР"
- Actual: "PA3MEP" (ký tự Cyrillic bị nhận dạng thành Latin)
- Root Cause: Xung đột model tiếng Trung + tiếng Nga trong EasyOCR

**Example 3: Ký tự có confidence thấp bị lọc bỏ**
- Input: Nhãn mác có chữ "尺码" (size) với confidence 0.65
- Expected: "尺码" được giữ lại
- Actual: "" (bị lọc bỏ do confidence < 0.8)
- Root Cause: Ngưỡng confidence_threshold quá cao

**Example 4: Edge case - Ký tự đơn lẻ bị loại bỏ**
- Input: Nhãn mác có chữ "码" (size) đứng riêng
- Expected: "码" được giữ lại
- Actual: "" (bị loại bỏ bởi logic "isolated single characters")
- Root Cause: Hàm clean_text() không nhận diện đúng ký tự CJK

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- Xử lý ảnh tiếng Anh đơn thuần phải tiếp tục hoạt động với `preprocess_for_ocr()` tiêu chuẩn (upscale 2x)
- Logic PSM comparison (PSM 3 vs PSM 6) trong Tesseract phải tiếp tục hoạt động
- HybridOCR fallback logic (confidence < 60%, garbage detection) phải tiếp tục được áp dụng
- Levenshtein similarity calculation phải tiếp tục hoạt động như hiện tại
- Performance target < 1s per ROI phải được duy trì
- Error handling với try-except phải tiếp tục hoạt động
- Debug image saving vào `temp/debug_ocr/` phải tiếp tục hoạt động

**Scope:**
Tất cả các input KHÔNG chứa tiếng Trung hoặc tiếng Nga phức tạp phải hoạt động hoàn toàn giống như trước. Điều này bao gồm:
- Nhãn mác tiếng Anh đơn thuần
- Nhãn mác tiếng Hy Lạp (Greek)
- Các trường hợp OCR thất bại (empty image, garbage text)
- Dual-side inspection logic (cả hai mặt phải ĐẠT)

## Hypothesized Root Cause

Dựa trên phân tích bug description và codebase, các nguyên nhân có khả năng cao nhất là:

### 1. **Insufficient Image Upscaling**
Hàm `preprocess_for_ocr()` hiện tại chỉ upscale 2x với CLAHE clipLimit=2.0. Đối với ký tự tiếng Trung phức tạp (nhiều nét như "动", "鞋"), độ phân giải này chưa đủ để OCR engine phân biệt các nét chữ.

**Evidence:**
- File `image_processor.py` line 50-60: `fx=2.0, fy=2.0, interpolation=cv2.INTER_LANCZOS4`
- CLAHE clipLimit=2.0 có thể chưa đủ mạnh cho vùng có độ tương phản thấp

**Solution:**
- Triển khai `preprocess_for_ocr_aggressive()` với upscale 3x (fx=3.0, fy=3.0)
- Tăng CLAHE clipLimit lên 3.0 cho vùng có tiếng Trung

### 2. **EasyOCR Language Model Conflict**
Hàm `_map_lang_to_easy()` trong `ocr_engines.py` (line 450-490) hiện tại load đồng thời ['ch_sim', 'en', 'ru'], vi phạm quy tắc tương thích của EasyOCR: **Chinese MUST be paired with English only**.

**Evidence:**
- File `ocr_engines.py` line 470-490: Logic mapping không kiểm tra xung đột Chinese + Russian
- EasyOCR documentation: "Chinese models are incompatible with other language models except English"

**Solution:**
- Sửa logic `_map_lang_to_easy()`: Nếu có 'ch_sim' thì chỉ return ['ch_sim', 'en']
- Không load 'ru' cùng với 'ch_sim'

### 3. **Overly Strict Confidence Threshold**
DataManager hiện tại sử dụng `confidence_threshold = 0.8` (file `data_manager.py` line 60). Các ký tự tiếng Trung/Nga khó có thể có confidence từ 0.4-0.8, bị đánh giá là "CHƯA CHẮC CHẮN" và có thể bị lọc bỏ.

**Evidence:**
- File `data_manager.py` line 60: `self.confidence_threshold = 0.8`
- File `data_manager.py` line 250-260: Logic `_determine_status()` trả về "CHƯA CHẮC CHẮN" nếu confidence < 0.8

**Solution:**
- Hạ ngưỡng xuống 0.4 tạm thời để kiểm tra xem các ký tự bị mất có xuất hiện lại không
- Nếu có hiệu quả, cân nhắc điều chỉnh ngưỡng động dựa trên ngôn ngữ

### 4. **Aggressive Text Cleaning**
Hàm `clean_text()` trong `data_manager.py` (line 150-200) có logic loại bỏ "isolated single characters" để xóa noise. Tuy nhiên, logic này có thể vô tình loại bỏ ký tự CJK hoặc Cyrillic hợp lệ.

**Evidence:**
- File `data_manager.py` line 180-195: Logic kiểm tra `len(word) > 1` có thể loại bỏ ký tự đơn lẻ
- Có hàm `_contains_cjk_or_cyrillic()` để bảo vệ, nhưng cần xác nhận hoạt động đúng

**Solution:**
- Xác nhận logic `_contains_cjk_or_cyrillic()` hoạt động đúng
- Thêm logging chi tiết để theo dõi ký tự nào bị loại bỏ

## Correctness Properties

Property 1: Bug Condition - Multilingual Character Extraction

_For any_ input image containing Chinese Simplified or Russian Cyrillic characters where the bug condition holds (isBugCondition returns true), the fixed OCR pipeline SHALL extract all characters correctly with appropriate preprocessing (upscale 3x for Chinese regions, correct language model loading), and the final result SHALL contain all expected characters without loss or misrecognition.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 2.10, 2.11, 2.12**

Property 2: Preservation - Non-Multilingual Input Behavior

_For any_ input that does NOT contain complex Chinese or Russian characters (isBugCondition returns false), the fixed code SHALL produce exactly the same behavior as the original code, preserving standard preprocessing (upscale 2x), Tesseract PSM comparison, HybridOCR fallback logic, performance targets (< 1s), and error handling mechanisms.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10**

## Fix Implementation

### Changes Required

Giả sử phân tích root cause của chúng ta là đúng, các thay đổi cần thiết như sau:

#### **File 1**: `src/processing_layer/image_processor.py`

**Function**: `preprocess_for_ocr_aggressive()` (đã tồn tại, cần sử dụng)

**Specific Changes**:
1. **Xác nhận hàm đã triển khai đúng**: Kiểm tra line 350-400 trong `image_processor.py`
   - Upscale 3x: `fx=3.0, fy=3.0, interpolation=cv2.INTER_LANCZOS4`
   - CLAHE clipLimit=3.0: `clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))`
   - Sharpen mạnh hơn với kernel `[[-1, -2, -1], [-2, 13, -2], [-1, -2, -1]]`

2. **Thêm logging**: Log kích thước ảnh sau upscale để xác nhận
   ```python
   logger.info(f"Aggressive upscale: {gray.shape} → {upscaled.shape} (3x)")
   ```

3. **Thêm debug image saving**: Lưu ảnh trung gian với prefix "aggressive"
   ```python
   if save_debug:
       _save_debug_image(upscaled, '2_upscaled_3x_aggressive', debug_prefix)
   ```

#### **File 2**: `src/processing_layer/ocr_engines.py`

**Function**: `HybridOCR._map_lang_to_easy()` (line 450-490)

**Specific Changes**:
1. **Sửa logic mapping để tuân thủ quy tắc EasyOCR**: Thêm kiểm tra Chinese trước khi return
   ```python
   # CRITICAL: Chinese MUST be paired with English ONLY
   if has_chinese:
       # Keep only Chinese + English, REMOVE Russian
       chinese_lang = [lang for lang in easy_langs if lang in ['ch_sim', 'ch_tra']][0]
       return [chinese_lang, 'en']  # BẮT BUỘC: Chỉ Chinese + English
   ```

2. **Thêm logging cảnh báo**: Cảnh báo khi phát hiện xung đột
   ```python
   if has_chinese and 'ru' in easy_langs:
       logger.warning("Detected Chinese + Russian conflict, removing Russian from EasyOCR")
   ```

3. **Thêm unit test**: Kiểm tra mapping với input 'eng+chi_sim+rus'
   - Expected output: ['ch_sim', 'en'] (không có 'ru')

#### **File 3**: `src/processing_layer/data_manager.py`

**Function**: `DataManager.__init__()` (line 50-65)

**Specific Changes**:
1. **Hạ ngưỡng confidence tạm thời**: Thay đổi từ 0.8 xuống 0.4
   ```python
   self.confidence_threshold = 0.4  # Lowered from 0.8 to capture more characters
   logger.warning("Confidence threshold lowered to 0.4 for multilingual testing")
   ```

2. **Thêm comment giải thích**: Ghi chú lý do thay đổi
   ```python
   # TEMPORARY: Lowered to 0.4 to investigate character loss in Chinese/Russian
   # TODO: Consider dynamic threshold based on detected language
   ```

**Function**: `DataManager.clean_text()` (line 150-200)

**Specific Changes**:
1. **Xác nhận logic bảo vệ CJK/Cyrillic**: Kiểm tra hàm `_contains_cjk_or_cyrillic()` (line 210-225)
   - Đảm bảo range Unicode đúng: CJK `\u4e00-\u9fff`, Cyrillic `\u0400-\u04ff`

2. **Thêm logging chi tiết**: Log ký tự nào bị loại bỏ
   ```python
   for word in words:
       if not (len(word) > 1 or word.isdigit() or self._contains_cjk_or_cyrillic(word)):
           logger.debug(f"Removed isolated character: '{word}'")
       else:
           cleaned_words.append(word)
   ```

3. **Thêm Unicode validation**: Cảnh báo nếu phát hiện ký tự ngoài phạm vi
   ```python
   for char in text:
       if ord(char) > 0xFFFF:
           logger.warning(f"Detected high Unicode character: U+{ord(char):04X}")
   ```

#### **File 4**: `src/processing_layer/ocr_engines.py` (HybridOCR)

**Function**: `HybridOCR.extract_text()` (line 500-550)

**Specific Changes**:
1. **Sử dụng aggressive preprocessing cho Chinese**: Thêm logic phát hiện ngôn ngữ
   ```python
   # Detect if Chinese is in language list
   if 'chi_sim' in self.lang or 'ch_sim' in self._easy_langs:
       from .image_processor import preprocess_for_ocr_aggressive
       preprocessed = preprocess_for_ocr_aggressive(original_image)
       logger.info("Using aggressive preprocessing for Chinese text")
   else:
       preprocessed = preprocess_for_ocr(original_image, save_debug=True)
   ```

2. **Thêm logging cho Mặt 2**: In ra console đầy đủ thông tin
   ```python
   logger.info(f"[VERSO] Image size after upscale: {preprocessed.shape}")
   logger.info(f"[VERSO] Extracted text: '{ocr_result.full_text}'")
   logger.info(f"[VERSO] Average confidence: {avg_confidence*100:.1f}%")
   logger.info(f"[VERSO] Number of regions: {len(ocr_result.regions)}")
   ```

## Testing Strategy

### Validation Approach

Chiến lược testing tuân theo phương pháp hai giai đoạn: đầu tiên, tìm counterexamples để chứng minh bug trên code chưa sửa, sau đó xác minh fix hoạt động đúng và bảo toàn hành vi hiện tại.

### Exploratory Bug Condition Checking

**Goal**: Tìm counterexamples chứng minh bug TRƯỚC KHI triển khai fix. Xác nhận hoặc bác bỏ phân tích root cause. Nếu bác bỏ, cần phân tích lại.

**Test Plan**: Viết tests mô phỏng xử lý nhãn mác có tiếng Trung/Nga và assert rằng các ký tự được trích xuất đầy đủ. Chạy tests trên code CHƯA SỬA để quan sát failures và hiểu root cause.

**Test Cases**:
1. **Chinese Complex Characters Test**: Xử lý nhãn mác có chữ "运动鞋" (will fail on unfixed code - thiếu ký tự "动")
2. **Russian Cyrillic Test**: Xử lý nhãn mác có chữ "РАЗМЕР" (will fail on unfixed code - nhận dạng sai thành Latin)
3. **Low Confidence Chinese Test**: Xử lý nhãn mác có chữ "尺码" với confidence 0.65 (will fail on unfixed code - bị lọc bỏ)
4. **Isolated CJK Character Test**: Xử lý nhãn mác có chữ "码" đứng riêng (may fail on unfixed code - bị loại bỏ bởi clean_text)

**Expected Counterexamples**:
- Ký tự tiếng Trung bị mất trong kết quả cuối cùng
- Ký tự tiếng Nga bị nhận dạng sai thành Latin
- Ký tự có confidence 0.4-0.8 bị lọc bỏ
- Possible causes: upscale không đủ, xung đột model, ngưỡng confidence quá cao, logic clean_text quá aggressive

### Fix Checking

**Goal**: Xác minh rằng với tất cả inputs thỏa mãn bug condition, hàm đã sửa tạo ra hành vi mong muốn.

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition(input) DO
  # Apply fixed preprocessing
  IF input.contains_chinese THEN
    preprocessed := preprocess_for_ocr_aggressive(input.image)
  ELSE
    preprocessed := preprocess_for_ocr(input.image)
  END IF
  
  # Apply fixed OCR with correct language mapping
  ocr_result := HybridOCR_fixed.extract_text(preprocessed)
  
  # Apply fixed data manager with lowered threshold
  final_result := DataManager_fixed.process_roi(input.image)
  
  # Assert all expected characters are present
  ASSERT final_result.full_text CONTAINS all_expected_characters
  ASSERT final_result.confidence >= 0.4  # Lowered threshold
  ASSERT NO characters are lost or misrecognized
END FOR
```

### Preservation Checking

**Goal**: Xác minh rằng với tất cả inputs KHÔNG thỏa mãn bug condition, hàm đã sửa tạo ra kết quả giống hệt hàm gốc.

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition(input) DO
  # Original behavior
  original_result := original_pipeline(input.image)
  
  # Fixed behavior
  fixed_result := fixed_pipeline(input.image)
  
  # Assert identical behavior
  ASSERT fixed_result.full_text = original_result.full_text
  ASSERT fixed_result.confidence = original_result.confidence
  ASSERT fixed_result.processing_time <= original_result.processing_time + 0.1s
  ASSERT fixed_result.status = original_result.status
END FOR
```

**Testing Approach**: Property-based testing được khuyến nghị cho preservation checking vì:
- Tự động sinh nhiều test cases trên toàn bộ input domain
- Phát hiện edge cases mà unit tests thủ công có thể bỏ sót
- Cung cấp đảm bảo mạnh mẽ rằng hành vi không thay đổi với tất cả non-buggy inputs

**Test Plan**: Quan sát hành vi trên code CHƯA SỬA trước với inputs tiếng Anh, sau đó viết property-based tests để capture hành vi đó.

**Test Cases**:
1. **English-Only Preservation**: Quan sát rằng nhãn mác tiếng Anh được xử lý với upscale 2x trên unfixed code, sau đó viết test để xác minh điều này tiếp tục sau fix
2. **Greek Text Preservation**: Quan sát rằng nhãn mác tiếng Hy Lạp hoạt động đúng trên unfixed code, sau đó viết test để xác minh điều này tiếp tục sau fix
3. **Performance Preservation**: Quan sát rằng processing time < 1s trên unfixed code, sau đó viết test để xác minh điều này tiếp tục sau fix
4. **Error Handling Preservation**: Quan sát rằng empty image trả về status "KHÔNG ĐẠT" trên unfixed code, sau đó viết test để xác minh điều này tiếp tục sau fix

### Unit Tests

- Test `preprocess_for_ocr_aggressive()` với ảnh có ký tự tiếng Trung phức tạp
- Test `_map_lang_to_easy()` với input 'eng+chi_sim+rus' → expected ['ch_sim', 'en']
- Test `_map_lang_to_easy()` với input 'eng+rus' → expected ['en', 'ru']
- Test `clean_text()` với ký tự CJK đơn lẻ → expected giữ lại
- Test `_determine_status()` với confidence 0.65 và threshold 0.4 → expected "ĐẠT"
- Test edge case: ảnh rất nhỏ (50x50) với upscale 3x → expected không crash

### Property-Based Tests

- Generate random nhãn mác có tiếng Trung/Nga và verify tất cả ký tự được trích xuất
- Generate random nhãn mác tiếng Anh và verify hành vi giống hệt code gốc
- Generate random confidence scores từ 0.4-1.0 và verify status được xác định đúng
- Test across nhiều kích thước ảnh (50x50 đến 1000x1000) để verify performance < 1s

### Integration Tests

- Test full pipeline: Load ảnh Mặt 2 (Verso) có tiếng Trung → preprocess → OCR → clean → verify kết quả
- Test dual-side inspection: Mặt 1 (Recto) tiếng Anh + Mặt 2 (Verso) tiếng Trung → verify cả hai ĐẠT
- Test fallback logic: Tesseract fails → EasyOCR với aggressive preprocessing → verify success
- Test logging: Verify console output có đầy đủ thông tin cho Mặt 2 (kích thước, text, confidence, regions)

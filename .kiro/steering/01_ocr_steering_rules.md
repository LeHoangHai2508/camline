# OCR & Image Processing Steering

## 📸 Quy tắc Tiền xử lý (Golden Config)
- **BẮT BUỘC**: Upscale 2x bằng `cv2.INTER_LANCZOS4` trước khi OCR[cite: 6].
- **Quy trình**: Upscale 2x → Sharpen → CLAHE (2.0) → Otsu Threshold[cite: 6].
- **An toàn**: Mọi thao tác phần cứng/xử lý ảnh phải bọc trong `try-except`[cite: 7].

## 🔤 Quy tắc Nhận diện (OCR Engine)
- **Engine**: Ưu tiên EasyOCR cho đa ngôn ngữ (en, ru, ch_sim). Tesseract là fallback[cite: 5].
- **Mapping**: `ell` (Tesseract) ↔ `el` (EasyOCR).
- **So khớp**: Triển khai theo thứ tự: Exact Match → Regex → Fuzzy Match[cite: 3, 6].

## ⚠️ Cảnh báo Hiệu năng
- Nếu phát hiện logic làm chậm tốc độ xử lý (>1s), AI phải cảnh báo và đề xuất tối ưu ngay[cite: 1, 3].
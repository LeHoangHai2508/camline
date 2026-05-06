Hải ơi, đây là bản **`CLAUDE.md`** đã được tối ưu hóa để biến Kiro từ một AI thông thường thành "Tổng chỉ huy" của hệ thống Cam AI. File này sẽ ép Kiro phải đọc các "steering" từ `.kiro/agents/` và tuân thủ các "rules" từ `.claude/rules/` trong mọi hành động.

Bạn hãy copy đoạn dưới đây và ghi đè vào file `CLAUDE.md` ở thư mục gốc nhé:

---

# 🤖 CLAUDE.md - CAM AI STEERING CENTER

## 🎯 Bối cảnh dự án (Project Context)
- **Hệ thống**: Kiểm tra tem nhãn 2 mặt tự động sử dụng 2 Camera (Upper & Lower)[cite: 5].
- **Mục tiêu**: OCR và Pattern Matching để so sánh với template trong SQLite[cite: 5].
- **Ràng buộc vàng**: Thời gian xử lý End-to-End **< 1 giây**[cite: 3, 5].
- **Logic quyết định**: OK chỉ khi `(Camera 1 == OK) AND (Camera 2 == OK)`[cite: 5, 6].

---

## 🧠 Hệ thống Sub-Agents chuyên gia (.kiro/agents/)
Mọi tác vụ phức tạp phải được điều phối thông qua các chuyên gia sau (gọi bằng `@` hoặc `invokeSubAgent`):

*   **@image_processor**: Chuyên gia xử lý ảnh OpenCV. Chịu trách nhiệm về "Golden Config" (Upscale 2x, Sharpen, CLAHE, Otsu) để tối ưu độ nét[cite: 6, 7].
*   **@ocr_engine**: Kỹ sư AI OCR. Quản lý HybridOCR (EasyOCR ưu tiên, Tesseract fallback) và mapping đa ngôn ngữ (en, ru, ch_sim)[cite: 5, 6].
*   **@data_manager**: Chuyên gia dữ liệu. Quản lý SQLite, hậu xử lý text, tính toán điểm số và lưu trữ bằng chứng[cite: 3, 4].

---

## 📜 Quy tắc Steering & Rules (.claude/rules/)
Tuyệt đối tuân thủ các bộ quy tắc sau trong mọi chu kỳ phát triển:

1.  **Hành vi & An toàn (`00_general_behavior_and_safety.md`)**:
    - Không xóa file tùy tiện. Không phá vỡ pipeline lõi. Mọi kết nối phần cứng phải nằm trong `try-except`[cite: 7].
2.  **Phát triển Code (`development-rules.md`)**:
    - **SQLite First**: Ưu tiên DB hơn file thô.
    - **Performance**: Phải dùng Threading/Multiprocessing cho 2 camera chạy song song[cite: 3].
3.  **Kiến trúc Hệ thống (`design.md`)**:
    - Module hóa nghiêm ngặt: Database Layer $\neq$ Hardware Layer $\neq$ Engine Layer[cite: 2].
4.  **Quy trình làm việc (`workflow.md`)**:
    - Tuân thủ luồng: Trigger $\rightarrow$ Process $\rightarrow$ Compare $\rightarrow$ Decision[cite: 6].

---

## 🛠 Lệnh điều khiển nhanh (Quick Commands)
- **Khởi động**: `python demo_ui.py`
- **Kiểm tra OCR**: `python test_ocr_hybrid_easy.py`
- **Verify Rules**: `@reviewer Hãy kiểm tra code mới so với development-rules.md`
- **Update Memory**: Luôn cập nhật tiến độ vào `memory.md` sau mỗi task[cite: 1].

---

## ⚠️ Lưu ý quan trọng
- **BẮT BUỘC** sử dụng **EasyOCR** cho nội dung đa ngôn ngữ (Nga/Trung).
- **KHÔNG ĐƯỢC** sử dụng NumPy >= 2.0 (Dùng `numpy<2` để đảm bảo tương thích)[cite: 5].
- Luôn giữ docstring và comment khi chỉnh sửa mã nguồn cũ[cite: 1, 7].

---

### 💡 Cách sử dụng sau khi cập nhật:
Bây giờ mỗi khi bạn mở một Session mới, Kiro sẽ đọc file này và tự hiểu nó phải làm gì. Bạn chỉ cần ra lệnh đơn giản như:
*   *"@ocr_engine Hãy sửa lỗi trích xuất tiếng Trung trong file ocr_engines.py dựa trên Steering Rules"*
*   *"@image_processor Hãy tối ưu hóa bước Sharpening để đạt mục tiêu < 1s"*
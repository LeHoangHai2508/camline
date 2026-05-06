# Project Context - Cam AI

## 🎯 Bối cảnh dự án
- **Mô tả:** Hệ thống sử dụng 2 Camera (Upper & Lower) để chụp ảnh sản phẩm trên dây chuyền.
- **Mục tiêu:** Thực hiện OCR và khớp mẫu (Pattern Matching) để so sánh với template lưu trong SQLite.
- **Ràng buộc:** Thời gian xử lý tổng cộng (End-to-End) phải < 1 giây.
- **Logic cốt lõi:** Kết quả cuối cùng là OK chỉ khi: (Camera 1 == OK) AND (Camera 2 == OK).

## 🛠 Tech Stack & Môi trường
- **Language:** Python 3.x
- **Database:** SQLite (Dùng để lưu cấu hình Template, Log quét, Metadata).
- **IDE:** VS Code / Kiro / Antigravity.
- **Libraries:** OpenCV, Tesseract/PaddleOCR, sqlite3.

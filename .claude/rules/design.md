# DESIGN: Kiến trúc dự án Cam AI

Dự án áp dụng kiến trúc Module hóa (Modular Architecture). Các thành phần không được gọi chéo nhau lung tung:
- `Database Layer`: Chỉ giao tiếp với SQLite.
- `Hardware Layer`: Chỉ xử lý Camera và tín hiệu IoT.
- `Engine Layer`: Core logic, nhận ảnh từ Hardware Layer, nhận Template từ Database Layer, xử lý OCR và đưa ra kết quả.
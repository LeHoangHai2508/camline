# Workflow

## 🔄 Luồng công việc

### 1. Trigger
Nhận tín hiệu chụp ảnh từ hệ thống điều khiển.

### 2. Process
- Chụp 2 ảnh tuần tự cam 1 chụp trước cam 2 chụp sau  
- Crop vùng quan tâm (ROI)
- Trích xuất OCR từ vùng ROI

### 3. Compare
So sánh kết quả OCR với giá trị mẫu trong database:
- Exact Match (ưu tiên cao nhất)
- Regex Match (nếu Exact fail)
- Fuzzy Match (nếu Regex fail)

### 4. Decision
#### Side Decision
Phân loại kết quả từng mặt (OK/NG).

#### Final Decision
- Tổng hợp kết quả: OK chỉ khi (Camera 1 == OK) AND (Camera 2 == OK)
- Gửi kết quả OK/NG ra ngoại vi
- Lưu log vào database

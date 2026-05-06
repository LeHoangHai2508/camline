# Development Rules

## 📜 Quy tắc phát triển

### 1. SQLite First
Luôn ưu tiên lưu trữ và truy vấn dữ liệu cấu hình từ SQLite thay vì file text/json thô.

### 2. Performance
Code phải được tối ưu hóa luồng (Threading/Multiprocessing) để đảm bảo 2 camera chạy song song.
- Thời gian xử lý End-to-End phải < 1 giây
- Sử dụng threading/multiprocessing cho xử lý song song

### 3. Accuracy
Triển khai 3 cấp độ so sánh:
1. **Exact Match:** So sánh tuyệt đối
2. **Regex:** So sánh theo định dạng
3. **Fuzzy:** So sánh độ tương đồng

### 4. Error Handling
Nếu 1 trong 2 Camera lỗi kết nối, hệ thống phải:
- Dừng ngay lập tức
- Gửi tín hiệu báo động (IoT Publisher)
- Log chi tiết lỗi vào database

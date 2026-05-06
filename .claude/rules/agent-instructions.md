# Agent Instructions

## 🤖 Chỉ dẫn dành cho AI

### Trước khi code
- Luôn kiểm tra file `memory.md` để biết tiến độ hiện tại trước khi đề xuất code mới
- Đọc các rules liên quan trong `.claude/rules/` để hiểu rõ yêu cầu

### Khi viết code
- Đảm bảo có Docstring mô tả rõ Input/Output cho mọi hàm
- Cập nhật các hàm mới vào `skills/` để tái sử dụng
- Tuân thủ các quy tắc trong `development-rules.md`

### Performance monitoring
- Nếu phát hiện logic làm chậm tốc độ xử lý (>1s), phải cảnh báo người dùng ngay lập tức
- Đề xuất giải pháp tối ưu hóa cụ thể

### Code quality
- Viết code rõ ràng, dễ bảo trì
- Xử lý lỗi đầy đủ theo `development-rules.md`
- Test các trường hợp edge case

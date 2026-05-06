# Business Logic Steering

## ⚖️ Quy tắc Quyết định (Decision)
- **Quy tắc 2 Mặt**: Sản phẩm chỉ ĐẠT khi cả Mặt 1 và Mặt 2 đều Đạt.
- **Quy tắc Chụp lại**: Nếu SSIM < 0.85 hoặc OCR Confidence < 0.8 → Yêu cầu chụp lại (tối đa 2 lần).
- **3 Trạng thái**: ĐẠT / KHÔNG ĐẠT / CHƯA CHẮC CHẮN. Không ép kết quả khi ảnh kém chất lượng.

## 🚨 Phản ứng theo mức độ (Response)
- **Mức 1**: Hiển thị cảnh báo trên GUI Tkinter cho lỗi nhẹ.
- **Mức 2**: Còi/Đèn báo động cho lỗi Quan trọng (Size sai).
- **Mức 3**: DỪNG DÂY CHUYỀN cho lỗi Nghiêm trọng (Thành phần vải, Care symbols sai).

## 📦 Lưu trữ
- Lưu 4 ảnh gốc + ảnh Diff vào `data/evidences/`[cite: 4, 7].
- Xóa ảnh cũ > 30 ngày, ngoại trừ ảnh lỗi NG[cite: 7].
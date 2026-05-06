# Directory Structure

## 📂 Cấu trúc dự án
Tuân thủ nghiêm ngặt sơ đồ cây thư mục sau:

```
cam-ai/
├── .claude/
│   ├── rules/              # Quy tắc chi tiết
│   └── agents/             # Các sub-agent chuyên dụng
├── src/
│   ├── camera_handler.py   # Xử lý camera
│   ├── ocr_engine.py       # OCR engine
│   └── database_manager.py # Quản lý database
└── data/
    ├── templates/          # Ảnh template mẫu
    └── cam_ai.db          # SQLite database
```

## Quy tắc tổ chức
- `.claude/rules/`: Chứa các quy tắc phát triển chi tiết
- `.claude/agents/`: Các sub-agent chuyên dụng (researcher.md, reviewer.md)
- `src/`: Mã nguồn chính của hệ thống
- `data/`: Lưu trữ file SQLite và ảnh template mẫu

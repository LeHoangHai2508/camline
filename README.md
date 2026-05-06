# Cam AI Dual-Camera Label Inspection System

Hệ thống kiểm tra nhãn tự động sử dụng 2 camera (Upper & Lower) với OCR và Pattern Matching.

## Cấu trúc Dự án

```
cam-ai/
├── src/                    # Source code
│   ├── data_layer/        # Database và persistence
│   ├── processing_layer/  # Camera, OCR, Pattern Matching
│   │   ├── image_processor.py  # Golden Config preprocessing
│   │   ├── simple_ocr.py       # OCR engines (Tesseract, EasyOCR)
│   │   ├── pattern_matcher.py  # Template matching
│   │   └── camera_handler.py   # Camera control
│   ├── application_layer/ # Business logic
│   └── presentation_layer/# Tkinter UI
├── tests/                 # Test suites
│   ├── unit/             # Unit tests
│   ├── integration/      # Integration tests
│   └── performance/      # Performance tests
├── config/               # Configuration files
├── data/                 # Data storage
│   ├── database/        # SQLite database
│   ├── images/          # Captured images
│   └── templates/       # Template images
├── logs/                # Application logs
└── templates/           # Template storage
    ├── upper/          # Upper camera templates
    └── lower/          # Lower camera templates
```

## Cài đặt

```bash
# Cài đặt dependencies
pip install -r requirements.txt

# Cài đặt development dependencies
pip install -r requirements-dev.txt
```

## Sử dụng

```bash
# Chạy ứng dụng
python main.py
```

## Yêu cầu Hệ thống

- Python 3.9+
- 2 USB Cameras
- Windows/Linux/MacOS

## Performance Targets

- End-to-end processing: < 1000ms
- Camera capture: < 50ms per camera
- **Image preprocessing: < 500ms per image** (Golden Config)
- OCR processing: < 400ms per image
- Pattern matching: < 300ms per image

## Tài liệu Chi tiết

- [Image Processor Module](docs/IMAGE_PROCESSOR_README.md) - Golden Config preprocessing pipeline
- [Installation Guide](docs/done/INSTALLATION.md)
- [Configuration Guide](docs/done/CONFIGURATION_GUIDE.md)
- [User Guide](docs/done/UI_USER_GUIDE.md)

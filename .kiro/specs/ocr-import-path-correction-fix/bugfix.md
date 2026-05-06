# Bugfix Requirements Document

## Introduction

Codebase hiện tại có lỗi import path không nhất quán: nhiều files đang import OCR classes từ `simple_ocr.py` (legacy module) trong khi các classes thực tế (HybridOCR, TesseractOCR, OCRResult, EasyOCREngine, TextRegion) đều đã được định nghĩa trong `ocr_engines.py` (module chính thức).

**Tác động:**
- Import statements trỏ sai module
- Có thể gây lỗi runtime hoặc import errors
- Code không nhất quán về việc import từ đâu
- Khó bảo trì khi có 2 modules chứa classes trùng tên

**Phạm vi ảnh hưởng:**
- `src/application_layer/inspection_controller.py` - import từ `simple_ocr`
- Nhiều test files (test_template_ocr.py, test_preprocessing_only.py, test_paddle_fixes.py, test_ocr_upscaling.py, test_ocr_hybrid_easy.py, test_ocr_fix_simple.py, test_ocr_fix.py, test_final_performance.py, test_easyocr_integration.py, tests/unit/test_ocr_incomplete_text_bug.py)

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN `inspection_controller.py` imports `TesseractOCR, OCRResult` THEN the system imports from `..processing_layer.simple_ocr` instead of `..processing_layer.ocr_engines`

1.2 WHEN test files import `HybridOCR, EasyOCREngine, TesseractOCR, OCRResult, TextRegion, ROI` THEN the system imports from `src.processing_layer.simple_ocr` or `processing_layer.simple_ocr` instead of the canonical `ocr_engines` module

1.3 WHEN developers need to update OCR classes THEN they must maintain duplicate definitions in both `simple_ocr.py` and `ocr_engines.py`, causing maintenance overhead

1.4 WHEN new code is written THEN developers are confused about which module to import from (`simple_ocr` vs `ocr_engines`)

### Expected Behavior (Correct)

2.1 WHEN `inspection_controller.py` imports `TesseractOCR, OCRResult` THEN the system SHALL import from `..processing_layer.ocr_engines`

2.2 WHEN test files import OCR classes THEN the system SHALL import from `src.processing_layer.ocr_engines` (canonical module)

2.3 WHEN developers need to update OCR classes THEN they SHALL only modify `ocr_engines.py` (single source of truth)

2.4 WHEN new code is written THEN developers SHALL have clear guidance to import from `ocr_engines.py` only

### Unchanged Behavior (Regression Prevention)

3.1 WHEN OCR functionality is called after import path correction THEN the system SHALL CONTINUE TO extract text with the same accuracy and performance

3.2 WHEN `TesseractOCR` is instantiated THEN the system SHALL CONTINUE TO initialize with the same parameters and behavior

3.3 WHEN `HybridOCR` performs fallback logic THEN the system SHALL CONTINUE TO fallback from Tesseract to EasyOCR with the same conditions

3.4 WHEN `OCRResult` dataclass is used THEN the system SHALL CONTINUE TO contain the same fields (full_text, regions, processing_time, success, error_message)

3.5 WHEN existing tests run after import correction THEN the system SHALL CONTINUE TO pass all tests without behavioral changes

3.6 WHEN `simple_ocr.py` is kept for backward compatibility THEN the system SHALL CONTINUE TO support legacy code that hasn't been migrated yet

## Bug Condition Analysis

### Bug Condition Function

```pascal
FUNCTION isBugCondition(import_statement)
  INPUT: import_statement of type String
  OUTPUT: boolean
  
  // Returns true when import is from simple_ocr instead of ocr_engines
  RETURN (
    import_statement CONTAINS "from" AND
    import_statement CONTAINS "simple_ocr" AND
    import_statement CONTAINS "import" AND
    (
      import_statement CONTAINS "TesseractOCR" OR
      import_statement CONTAINS "HybridOCR" OR
      import_statement CONTAINS "EasyOCREngine" OR
      import_statement CONTAINS "OCRResult" OR
      import_statement CONTAINS "TextRegion" OR
      import_statement CONTAINS "ROI"
    )
  )
END FUNCTION
```

**Example buggy inputs:**
- `from ..processing_layer.simple_ocr import TesseractOCR, OCRResult`
- `from src.processing_layer.simple_ocr import HybridOCR`
- `from processing_layer.simple_ocr import EasyOCREngine`

### Property Specification

```pascal
// Property: Fix Checking - Correct Import Paths
FOR ALL import_statement WHERE isBugCondition(import_statement) DO
  corrected_import ← fix_import_path(import_statement)
  ASSERT corrected_import CONTAINS "ocr_engines" AND
         NOT (corrected_import CONTAINS "simple_ocr")
END FOR
```

**Expected corrected imports:**
- `from ..processing_layer.ocr_engines import TesseractOCR, OCRResult`
- `from src.processing_layer.ocr_engines import HybridOCR`
- `from processing_layer.ocr_engines import EasyOCREngine`

### Preservation Goal

```pascal
// Property: Preservation Checking - Non-OCR Imports Unchanged
FOR ALL import_statement WHERE NOT isBugCondition(import_statement) DO
  ASSERT import_statement_after_fix = import_statement_before_fix
END FOR
```

**Examples of imports that should NOT change:**
- `from ..processing_layer.camera_handler import DualCameraHandler`
- `from ..processing_layer.pattern_matcher import PatternMatcher`
- `from ..processing_layer.image_processor import preprocess_for_ocr`
- `import cv2`
- `import numpy as np`

## Affected Files

### Production Code
1. `src/application_layer/inspection_controller.py` (line 22)

### Test Files
2. `test_template_ocr.py` (line 35)
3. `test_preprocessing_only.py` (line 7)
4. `test_paddle_fixes.py` (line 20)
5. `test_ocr_upscaling.py` (line 13)
6. `test_ocr_hybrid_easy.py` (lines 13, 171)
7. `test_ocr_fix_simple.py` (line 12)
8. `test_ocr_fix.py` (line 12)
9. `test_final_performance.py` (line 15)
10. `test_easyocr_integration.py` (lines 22, 43, 64, 85, 105, 140)
11. `tests/unit/test_ocr_incomplete_text_bug.py` (line 29)

## Root Cause

`simple_ocr.py` là legacy module được giữ lại cho backward compatibility, nhưng các classes chính thức đã được migrate sang `ocr_engines.py`. Tuy nhiên, nhiều files vẫn import từ `simple_ocr.py` thay vì `ocr_engines.py`, gây ra sự không nhất quán.

## Success Criteria

✅ **Fix Verification:**
- Tất cả imports của OCR classes (TesseractOCR, HybridOCR, EasyOCREngine, OCRResult, TextRegion, ROI) đều trỏ đến `ocr_engines.py`
- Không còn imports từ `simple_ocr.py` cho các classes này

✅ **Preservation Verification:**
- Tất cả tests vẫn pass sau khi sửa imports
- OCR functionality hoạt động giống hệt như trước
- Không có behavioral changes trong runtime

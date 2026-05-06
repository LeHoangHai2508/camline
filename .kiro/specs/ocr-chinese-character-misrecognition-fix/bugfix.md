# Bugfix Requirements Document

## Introduction

This bugfix addresses Chinese character misrecognition in the OCR system where Traditional Chinese characters are being incorrectly recognized as garbage characters. For example, "越南" (Vietnam) is being misrecognized as "趱南". While Russian Cyrillic recognition is working correctly, Chinese text requires specific preprocessing and recognition parameter tuning to handle the complex stroke patterns of Han characters.

The fix involves three coordinated adjustments:
1. Softening image preprocessing to preserve Chinese character stroke integrity
2. Enabling EasyOCR paragraph mode for better multi-character recognition
3. Implementing proper language-specific deduplication in the double-pass OCR merge logic

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN processing Traditional Chinese text with `preprocess_for_ocr_aggressive` THEN the system applies excessive sharpening that breaks Chinese character strokes into fragments

1.2 WHEN processing Traditional Chinese text with `preprocess_for_ocr_aggressive` THEN the system applies CLAHE with clipLimit=2.0 which over-enhances and distorts complex Han character strokes

1.3 WHEN EasyOCR processes Chinese text in Pass 1 of double-pass OCR THEN the system does not use paragraph mode, causing individual characters to be recognized in isolation without contextual understanding

1.4 WHEN EasyOCR processes Chinese text in Pass 1 without paragraph mode THEN the system misrecognizes characters like "越南" as "趱南" due to fragmented stroke recognition

1.5 WHEN merging results from double-pass OCR (Pass 1: EasyOCR, Pass 2: Tesseract) THEN the system does not properly filter by language, causing duplicate text and mixed character sets in the final output

1.6 WHEN Pass 2 (Tesseract) processes the same image THEN the system may re-extract Chinese/English text already captured by Pass 1, resulting in duplicated content

### Expected Behavior (Correct)

2.1 WHEN processing Traditional Chinese text with `preprocess_for_ocr_aggressive` THEN the system SHALL disable sharpening completely to preserve smooth stroke continuity

2.2 WHEN processing Traditional Chinese text with `preprocess_for_ocr_aggressive` THEN the system SHALL reduce CLAHE clipLimit to 1.2 to provide gentle contrast enhancement without distorting character strokes

2.3 WHEN EasyOCR processes Chinese text in Pass 1 of double-pass OCR THEN the system SHALL enable paragraph mode with `paragraph=True` and `y_ths=-0.5` to recognize multi-character text as unified blocks

2.4 WHEN EasyOCR processes Chinese text in Pass 1 with paragraph mode enabled THEN the system SHALL correctly recognize characters like "越南製造" with proper stroke integrity and contextual understanding

2.5 WHEN merging results from double-pass OCR THEN the system SHALL filter Pass 1 (EasyOCR) to extract only CJK (Chinese/Japanese/Korean) and English characters

2.6 WHEN merging results from double-pass OCR THEN the system SHALL filter Pass 2 (Tesseract) to extract only Cyrillic (Russian) characters, preventing duplication of Chinese/English text

2.7 WHEN merging results from double-pass OCR THEN the system SHALL combine the language-filtered results to produce clean, non-duplicated multilingual text output

### Unchanged Behavior (Regression Prevention)

3.1 WHEN processing Russian Cyrillic text in Pass 2 (Tesseract) THEN the system SHALL CONTINUE TO correctly recognize Russian characters with existing preprocessing and configuration

3.2 WHEN processing English text in Pass 1 (EasyOCR) THEN the system SHALL CONTINUE TO correctly recognize English characters alongside Chinese text

3.3 WHEN using standard `preprocess_for_ocr` (2x upscale) for non-Chinese text THEN the system SHALL CONTINUE TO apply the existing Golden Config pipeline without modification

3.4 WHEN processing single-language text (not requiring double-pass) THEN the system SHALL CONTINUE TO use the existing single-pass OCR logic without triggering double-pass mode

3.5 WHEN calculating confidence scores and processing times THEN the system SHALL CONTINUE TO report accurate metrics for both single-pass and double-pass OCR operations

3.6 WHEN saving debug images during preprocessing THEN the system SHALL CONTINUE TO save intermediate images to `temp/debug_ocr/` with appropriate stage labels

3.7 WHEN the aggressive preprocessing function is called with `save_debug=False` THEN the system SHALL CONTINUE TO skip debug image saving for production performance

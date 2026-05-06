# Bugfix Requirements Document

## Introduction

This bugfix addresses a critical performance regression in the OCR processing pipeline that has resulted from recent changes. The system is currently experiencing slow processing times (>15 seconds total, >5 seconds for Side 1), unnecessary Tesseract execution on Side 1 causing misrecognition errors (e.g., 'Маде'), excessive upscaling (3x instead of optimal 2.5x), and incorrect metadata display in the UI. These issues have degraded the user experience and system efficiency.

The root causes include:
- Removal of the previously working "Partly Right" logic that intelligently selected OCR engines
- Introduction of heavy Unicode filtering that slows down processing
- Aggressive 3x upscaling that overloads CPU resources
- Tesseract running on Side 1 (Recto) where only EasyOCR should be used
- Deduplication code causing lag
- Metadata UI not displaying actual upscale factors and processing times

This bugfix will restore the system to its optimal performance state with Side 1 processing under 5 seconds and total processing under 15 seconds.

## Bug Analysis

### Current Behavior (Defect)

**1.1** WHEN processing Side 1 (Recto) THEN the system runs both EasyOCR and Tesseract instead of only EasyOCR

**1.2** WHEN Tesseract runs on Side 1 (Recto) THEN the system produces misrecognition errors such as 'Маде' and adds unnecessary processing time

**1.3** WHEN preprocessing images for OCR THEN the system applies 3x upscaling which causes excessive CPU load and slow processing

**1.4** WHEN processing both sides THEN the system takes more than 15 seconds total processing time (target: <15s)

**1.5** WHEN processing Side 1 (Recto) THEN the system takes more than 5 seconds (target: <5s)

**1.6** WHEN applying Unicode filtering THEN the system uses complex deduplication logic that causes lag

**1.7** WHEN displaying metadata in the UI THEN the system does not show the actual upscale factor (shows incorrect values instead of 2.5x)

**1.8** WHEN displaying metadata in the UI THEN the system does not show the actual processing time correctly

**1.9** WHEN processing Side 2 (Verso) THEN the system runs Tesseract unconditionally instead of selectively (only when Russian text is detected)

**1.10** WHEN the "Partly Right" logic was removed THEN the system lost intelligent OCR engine selection capability

### Expected Behavior (Correct)

**2.1** WHEN processing Side 1 (Recto) THEN the system SHALL run ONLY EasyOCR without invoking Tesseract

**2.2** WHEN processing Side 1 (Recto) THEN the system SHALL complete processing in less than 5 seconds

**2.3** WHEN preprocessing images for OCR THEN the system SHALL apply 2.5x upscaling instead of 3x upscaling

**2.4** WHEN processing both sides THEN the system SHALL complete total processing in less than 15 seconds

**2.5** WHEN processing Side 2 (Verso) THEN the system SHALL use selective double-pass OCR (run Tesseract only when Russian text is actually needed)

**2.6** WHEN applying text filtering THEN the system SHALL remove complex deduplication logic that causes lag

**2.7** WHEN displaying metadata in the UI THEN the system SHALL show the actual upscale factor (2.5x) from OCRResult.processed_image_shape

**2.8** WHEN displaying metadata in the UI THEN the system SHALL show the actual processing time from OCRResult.processing_time

**2.9** WHEN the `_display_preview` function is called THEN the system SHALL correctly read and display metadata from OCRResult objects

**2.10** WHEN the "Partly Right" logic is restored THEN the system SHALL intelligently select OCR engines based on side and content

### Unchanged Behavior (Regression Prevention)

**3.1** WHEN processing images with EasyOCR THEN the system SHALL CONTINUE TO use the Golden Config preprocessing pipeline (Lanczos4 upscale, sharpen, CLAHE, Otsu threshold)

**3.2** WHEN extracting text from both sides THEN the system SHALL CONTINUE TO return OCRResult objects with full_text, regions, processing_time, and success fields

**3.3** WHEN ROI selection is performed in the UI THEN the system SHALL CONTINUE TO allow interactive rectangle drawing on the canvas

**3.4** WHEN saving templates to the database THEN the system SHALL CONTINUE TO store recto_expected_text and verso_expected_text

**3.5** WHEN processing Side 1 (Recto) THEN the system SHALL CONTINUE TO apply 180-degree rotation

**3.6** WHEN multilingual text (Chinese + Russian) is detected on Side 2 THEN the system SHALL CONTINUE TO support double-pass OCR capability

**3.7** WHEN preprocessing for Chinese text THEN the system SHALL CONTINUE TO use the aggressive preprocessing variant (preprocess_for_ocr_aggressive)

**3.8** WHEN calculating text similarity THEN the system SHALL CONTINUE TO use normalized Levenshtein distance

**3.9** WHEN OCR extraction fails THEN the system SHALL CONTINUE TO return OCRResult with success=False and error_message

**3.10** WHEN debug mode is enabled THEN the system SHALL CONTINUE TO save intermediate preprocessing images to temp/debug_ocr/

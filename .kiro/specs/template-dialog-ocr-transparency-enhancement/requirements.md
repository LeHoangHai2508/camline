# Requirements Document

## Introduction

This feature enhances the Template Dialog UI (`template_dialog.py`) to provide comprehensive transparency into OCR processing operations. The enhancement addresses canvas stability issues and displays detailed OCR metadata including preprocessing dimensions, upscale ratios, processing modes (Single-Pass vs Double-Pass), and timing information. This transparency enables users to verify that the OCR engine is operating correctly with the expected preprocessing pipeline (3x upscale for small text) and helps diagnose OCR quality issues.

## Glossary

- **Template_Dialog**: The UI component in `template_dialog.py` that allows users to create label templates by selecting ROIs and processing them with OCR
- **OCRResult**: A dataclass containing OCR extraction results with metadata including `original_image_shape`, `processed_image_shape`, `processing_time`, `language_detected`, and `full_text`
- **ROISelector**: An interactive canvas-based component that allows users to select rectangular regions of interest by clicking and dragging
- **Canvas**: The Tkinter widget used to display images and handle ROI selection interactions
- **Double_Pass_OCR**: An OCR mode that runs two separate OCR engines sequentially (EasyOCR for Chinese/English, then Tesseract for Russian) and merges results
- **Upscale_Ratio**: The multiplication factor applied to image dimensions during preprocessing (e.g., 3.0x means 204x630 → 612x1890)
- **Processed_Size**: The image dimensions after preprocessing pipeline (upscaling, sharpening, CLAHE, thresholding)
- **Original_Size**: The image dimensions before any preprocessing is applied
- **HybridOCR**: The OCR engine class in `ocr_engines.py` that implements intelligent fallback and Double-Pass OCR for multilingual text
- **TemplateManager**: The application layer class that manages template creation and delegates OCR extraction to the appropriate engine

## Requirements

### Requirement 1: Canvas Stability During ROI Selection

**User Story:** As a template creator, I want the canvas to remain stable during ROI selection operations, so that I can reliably select regions without crashes or errors.

#### Acceptance Criteria

1. WHEN the user clicks "Select Recto ROI", THE Template_Dialog SHALL call `self.image_canvas.update_idletasks()` before creating the ROISelector instance
2. WHEN the user clicks "Select Verso ROI", THE Template_Dialog SHALL call `self.image_canvas.update_idletasks()` before creating the ROISelector instance
3. WHEN the user clicks "Select Washing Symbols", THE Template_Dialog SHALL call `self.image_canvas.update_idletasks()` before creating the ROISelector instance
4. IF the Canvas widget does not exist, THEN THE Template_Dialog SHALL return safely without raising ValueError
5. WHEN the Canvas widget is destroyed or invalid, THE ROISelector SHALL detect this condition and exit gracefully in all mouse event handlers

### Requirement 2: OCRResult Object Storage

**User Story:** As a template creator, I want the system to capture complete OCR metadata, so that I can see detailed information about the OCR processing that was performed.

#### Acceptance Criteria

1. WHEN the user clicks "Process", THE Template_Dialog SHALL store the complete OCRResult object from Recto processing in `self.recto_ocr_result`
2. WHEN the user clicks "Process", THE Template_Dialog SHALL store the complete OCRResult object from Verso processing in `self.verso_ocr_result`
3. THE Template_Dialog SHALL preserve backward compatibility by extracting `full_text` strings from OCRResult objects for existing code paths
4. WHEN OCR extraction fails, THE Template_Dialog SHALL store an OCRResult object with `success=False` and an appropriate error message

### Requirement 3: OCR Metadata Display in Preview Panel

**User Story:** As a template creator, I want to see comprehensive OCR processing information in the preview panel, so that I can verify the OCR engine is working correctly and diagnose any quality issues.

#### Acceptance Criteria

1. WHEN OCR processing completes successfully, THE Template_Dialog SHALL display the Original Size in format "WxH" (e.g., "204x630")
2. WHEN OCR processing completes successfully, THE Template_Dialog SHALL display the Processed Size in format "WxH" (e.g., "612x1890")
3. WHEN OCR processing completes successfully, THE Template_Dialog SHALL calculate and display the Upscale Ratio as "N.Nx" (e.g., "3.0x")
4. WHEN the OCRResult contains `language_detected == 'multilingual_double_pass'`, THE Template_Dialog SHALL display "Mode: Double-Pass (EasyOCR + Tesseract)"
5. WHEN the OCRResult contains a `language_detected` value other than 'multilingual_double_pass', THE Template_Dialog SHALL display "Mode: Single-Pass ({language_detected})"
6. WHEN OCR processing completes, THE Template_Dialog SHALL display the total processing time from `ocr_result.processing_time` in format "N.NNNs"
7. WHEN OCR processing fails, THE Template_Dialog SHALL display "❌ OCR Failed" with the error message
8. THE Template_Dialog SHALL format all OCR metadata in a clear, readable layout with appropriate labels and spacing

### Requirement 4: Upscale Ratio Calculation

**User Story:** As a template creator, I want to see the actual upscale ratio that was applied during preprocessing, so that I can verify the system is using the correct preprocessing configuration (3x for small text).

#### Acceptance Criteria

1. WHEN both `original_image_shape` and `processed_image_shape` are available in OCRResult, THE Template_Dialog SHALL calculate the width ratio as `processed_width / original_width`
2. WHEN both `original_image_shape` and `processed_image_shape` are available in OCRResult, THE Template_Dialog SHALL calculate the height ratio as `processed_height / original_height`
3. THE Template_Dialog SHALL use the width ratio as the primary upscale ratio for display
4. THE Template_Dialog SHALL format the upscale ratio with one decimal place followed by "x" (e.g., "3.0x")
5. WHEN either `original_image_shape` or `processed_image_shape` is missing, THE Template_Dialog SHALL display "N/A" for the upscale ratio

### Requirement 5: Double-Pass OCR Mode Detection

**User Story:** As a template creator, I want to know when Double-Pass OCR mode is active, so that I understand why processing takes longer and can verify multilingual text is being handled correctly.

#### Acceptance Criteria

1. WHEN the HybridOCR engine executes Double-Pass OCR, THE HybridOCR SHALL set `language_detected = 'multilingual_double_pass'` in the returned OCRResult
2. WHEN the Template_Dialog receives an OCRResult with `language_detected == 'multilingual_double_pass'`, THE Template_Dialog SHALL display "Mode: Double-Pass (EasyOCR + Tesseract)" in the preview panel
3. WHEN the HybridOCR engine executes single-pass OCR, THE HybridOCR SHALL set `language_detected` to the appropriate engine name (e.g., 'multilingual', 'tesseract')
4. THE Template_Dialog SHALL display the OCR mode information prominently in the metadata section of the preview panel

### Requirement 6: TemplateManager OCR Configuration Verification

**User Story:** As a system operator, I want to ensure TemplateManager loads the correct OCR configuration, so that Double-Pass OCR is triggered when processing multilingual labels with Chinese and Russian text.

#### Acceptance Criteria

1. WHEN TemplateManager is initialized with a ConfigurationManager, THE TemplateManager SHALL use the ConfigurationManager's OCR language configuration
2. WHEN the OCR language configuration contains 'chi_sim' and 'rus', THE TemplateManager SHALL select HybridOCR engine via `_select_ocr_engine()`
3. WHEN HybridOCR is selected with 'chi_sim' and 'rus' languages, THE HybridOCR SHALL automatically enable Double-Pass OCR mode
4. THE TemplateManager SHALL pass the complete OCRResult object (including all metadata) back to the Template_Dialog

### Requirement 7: Image Shape Metadata Capture

**User Story:** As a template creator, I want the OCR engine to capture image dimensions before and after preprocessing, so that the UI can display accurate size and upscale information.

#### Acceptance Criteria

1. WHEN the HybridOCR engine preprocesses an image, THE HybridOCR SHALL store the original image dimensions in `OCRResult.original_image_shape` as a tuple (height, width)
2. WHEN the HybridOCR engine preprocesses an image, THE HybridOCR SHALL store the processed image dimensions in `OCRResult.processed_image_shape` as a tuple (height, width)
3. THE HybridOCR SHALL capture image shapes for both single-pass and Double-Pass OCR modes
4. WHEN OCR extraction fails, THE HybridOCR SHALL still attempt to populate image shape metadata if the preprocessing step succeeded

### Requirement 8: Preview Panel Format Function Enhancement

**User Story:** As a template creator, I want the preview panel to display OCR information in a clear, organized format, so that I can quickly understand the processing results and metadata.

#### Acceptance Criteria

1. THE Template_Dialog SHALL implement a `format_ocr_info()` helper function that accepts an OCRResult object and returns formatted text
2. THE `format_ocr_info()` function SHALL display metadata in the following order: Original Size, Processed Size, Upscale Ratio, OCR Mode, Processing Time
3. THE `format_ocr_info()` function SHALL use clear labels for each metadata field (e.g., "Original Size:", "Processed Size:", "Upscale Ratio:")
4. THE `format_ocr_info()` function SHALL handle missing metadata gracefully by displaying "N/A" for unavailable fields
5. THE `format_ocr_info()` function SHALL include the extracted text after the metadata section with a clear separator

### Requirement 9: Testing and Verification Support

**User Story:** As a developer, I want to verify the OCR transparency enhancements are working correctly, so that I can confirm the UI displays accurate preprocessing information.

#### Acceptance Criteria

1. WHEN testing with `demo_ui.py`, THE Template_Dialog SHALL display processed size with width >600px for Verso (Side 2) when 3x upscale is applied
2. WHEN testing with multilingual labels (Chinese + Russian), THE Template_Dialog SHALL display "Mode: Double-Pass (EasyOCR + Tesseract)"
3. THE Template_Dialog SHALL log all OCR metadata to the console for debugging purposes
4. WHEN the upscale ratio is calculated, THE Template_Dialog SHALL verify the ratio matches the expected preprocessing configuration (e.g., 3.0x)

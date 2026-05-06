# Requirements Document

## Introduction

This feature enhances the Template Management Dialog UI to provide transparency and visibility into the OCR processing pipeline. Currently, the UI only displays basic OCR results (extracted text), but the underlying OCR engine performs sophisticated preprocessing (upscaling, sharpening, CLAHE, thresholding) and Double-Pass OCR (EasyOCR + Tesseract fallback) for multilingual text. This feature makes these capabilities visible to users, helping them verify that preprocessing and Double-Pass OCR are working correctly.

## Glossary

- **Template_Dialog**: The Template Management Dialog UI component (`template_dialog.py`)
- **Template_Manager**: The application layer component that manages template creation (`template_manager.py`)
- **OCR_Engine**: The OCR processing engine that extracts text from images (`ocr_engines.py`)
- **OCR_Result**: A data structure containing extracted text, confidence scores, processing time, and metadata
- **Double_Pass_OCR**: A two-pass OCR strategy where Pass 1 uses EasyOCR for Chinese/English and Pass 2 uses Tesseract for Russian
- **Preprocessing**: Image enhancement pipeline including upscaling, sharpening, CLAHE, and thresholding
- **Recto**: Side 1 of the label (automatically rotated 180 degrees)
- **Verso**: Side 2 of the label
- **Preview_Area**: The green text area in the Template Dialog that displays processing results

## Requirements

### Requirement 1: Display Image Preprocessing Information

**User Story:** As a template creator, I want to see the original and processed image dimensions, so that I can verify that preprocessing (upscaling) is working correctly.

#### Acceptance Criteria

1. WHEN the Template_Dialog processes a Recto image, THE Preview_Area SHALL display the original image dimensions in format "Original Size: {width}x{height}"
2. WHEN the Template_Dialog processes a Recto image, THE Preview_Area SHALL display the processed image dimensions in format "Processed Size: {width}x{height}"
3. WHEN the Template_Dialog processes a Verso image, THE Preview_Area SHALL display the original image dimensions in format "Original Size: {width}x{height}"
4. WHEN the Template_Dialog processes a Verso image, THE Preview_Area SHALL display the processed image dimensions in format "Processed Size: {width}x{height}"
5. THE Preview_Area SHALL display preprocessing information for both Recto and Verso sides separately

### Requirement 2: Display Double-Pass OCR Mode and Timing

**User Story:** As a template creator, I want to see when Double-Pass OCR is active and how long each pass takes, so that I can verify the OCR strategy is working correctly and understand processing performance.

#### Acceptance Criteria

1. WHEN Double_Pass_OCR is active for Recto, THE Preview_Area SHALL display "Mode: Double-Pass (EasyOCR + Tesseract)"
2. WHEN Double_Pass_OCR is active for Recto, THE Preview_Area SHALL display Pass 1 timing in format "Pass 1 (EasyOCR): {time}s"
3. WHEN Double_Pass_OCR is active for Recto, THE Preview_Area SHALL display Pass 2 timing in format "Pass 2 (Tesseract): {time}s"
4. WHEN Double_Pass_OCR is active for Recto, THE Preview_Area SHALL display total processing time in format "Total: {time}s"
5. WHEN Double_Pass_OCR is active for Verso, THE Preview_Area SHALL display "Mode: Double-Pass (EasyOCR + Tesseract)"
6. WHEN Double_Pass_OCR is active for Verso, THE Preview_Area SHALL display Pass 1 timing in format "Pass 1 (EasyOCR): {time}s"
7. WHEN Double_Pass_OCR is active for Verso, THE Preview_Area SHALL display Pass 2 timing in format "Pass 2 (Tesseract): {time}s"
8. WHEN Double_Pass_OCR is active for Verso, THE Preview_Area SHALL display total processing time in format "Total: {time}s"
9. WHEN single-pass OCR is used, THE Preview_Area SHALL display "Mode: Single-Pass" with the engine name
10. WHEN single-pass OCR is used, THE Preview_Area SHALL display processing time in format "Processing Time: {time}s"

### Requirement 3: Refactor Template Manager to Return OCR Result Objects

**User Story:** As a developer, I want the Template_Manager to return full OCR_Result objects instead of just text strings, so that the UI can display detailed OCR information.

#### Acceptance Criteria

1. THE Template_Manager._extract_text_ocr() method SHALL return an OCR_Result object instead of a string
2. THE returned OCR_Result SHALL contain the extracted text in the full_text field
3. THE returned OCR_Result SHALL contain the processing_time field with the time taken for OCR
4. THE returned OCR_Result SHALL contain metadata about the processed image shape
5. WHEN Double_Pass_OCR is used, THE returned OCR_Result SHALL contain pass_results with timing for each pass
6. THE Template_Manager.create_from_image() method SHALL store OCR_Result objects for both Recto and Verso
7. THE Template_Manager SHALL maintain backward compatibility by extracting text from OCR_Result.full_text when needed

### Requirement 4: Update Template Dialog to Display OCR Metadata

**User Story:** As a template creator, I want to see detailed OCR information in the preview area, so that I can verify the OCR process is working correctly before saving the template.

#### Acceptance Criteria

1. THE Template_Dialog._display_preview() method SHALL display original image size for Recto
2. THE Template_Dialog._display_preview() method SHALL display processed image size for Recto
3. THE Template_Dialog._display_preview() method SHALL display OCR mode (Single-Pass or Double-Pass) for Recto
4. THE Template_Dialog._display_preview() method SHALL display processing time breakdown for Recto
5. THE Template_Dialog._display_preview() method SHALL display original image size for Verso
6. THE Template_Dialog._display_preview() method SHALL display processed image size for Verso
7. THE Template_Dialog._display_preview() method SHALL display OCR mode (Single-Pass or Double-Pass) for Verso
8. THE Template_Dialog._display_preview() method SHALL display processing time breakdown for Verso
9. THE Preview_Area SHALL organize information in a clear, readable format with section separators
10. THE Preview_Area SHALL display all information in the existing green text area without requiring UI layout changes

### Requirement 5: Extend OCR Result Data Structure for Pass Metadata

**User Story:** As a developer, I want the OCR_Result to contain detailed pass information, so that the UI can display Double-Pass OCR timing and metadata.

#### Acceptance Criteria

1. THE OCR_Result dataclass SHALL include an optional pass_results field containing a list of pass metadata
2. WHEN Double_Pass_OCR is used, THE pass_results field SHALL contain metadata for Pass 1 (EasyOCR)
3. WHEN Double_Pass_OCR is used, THE pass_results field SHALL contain metadata for Pass 2 (Tesseract)
4. THE pass metadata SHALL include the pass name (e.g., "Pass 1 (EasyOCR)")
5. THE pass metadata SHALL include the processing time for that pass
6. THE pass metadata SHALL include the number of text regions detected in that pass
7. WHEN single-pass OCR is used, THE pass_results field SHALL be empty or None
8. THE OCR_Result SHALL include a processed_image_shape field containing the dimensions of the preprocessed image

### Requirement 6: Preserve Preprocessing Information Through OCR Pipeline

**User Story:** As a developer, I want preprocessing information (original and processed dimensions) to flow through the OCR pipeline, so that the UI can display this information.

#### Acceptance Criteria

1. WHEN the OCR_Engine preprocesses an image, THE OCR_Engine SHALL record the original image dimensions
2. WHEN the OCR_Engine preprocesses an image, THE OCR_Engine SHALL record the processed image dimensions after upscaling
3. THE OCR_Engine SHALL include original_image_shape in the returned OCR_Result
4. THE OCR_Engine SHALL include processed_image_shape in the returned OCR_Result
5. THE preprocessing information SHALL be preserved for both single-pass and Double-Pass OCR
6. THE preprocessing information SHALL be available for both Recto and Verso processing

### Requirement 7: Display Confidence Scores in Preview

**User Story:** As a template creator, I want to see OCR confidence scores, so that I can assess the quality of text extraction.

#### Acceptance Criteria

1. WHEN OCR extracts text from Recto, THE Preview_Area SHALL display the average confidence score in format "Confidence: {score}%"
2. WHEN OCR extracts text from Verso, THE Preview_Area SHALL display the average confidence score in format "Confidence: {score}%"
3. THE confidence score SHALL be calculated as the average of all text region confidences
4. THE confidence score SHALL be displayed as a percentage with one decimal place
5. WHEN Double_Pass_OCR is used, THE Preview_Area SHALL display the overall merged confidence score

### Requirement 8: Maintain Backward Compatibility

**User Story:** As a developer, I want the refactoring to maintain backward compatibility, so that existing code continues to work without modifications.

#### Acceptance Criteria

1. THE Template_Manager SHALL continue to support existing code that expects text strings
2. THE Template_Dialog SHALL handle both old string-based results and new OCR_Result objects
3. THE refactoring SHALL NOT break existing template creation workflows
4. THE refactoring SHALL NOT require changes to the database schema
5. THE refactoring SHALL NOT affect template loading or inspection workflows


# Bugfix Requirements Document

## Introduction

The Template Management Dialog crashes with a `TclError` when users attempt to select ROI (Region of Interest) regions after uploading an image. This critical bug blocks the entire template creation workflow, preventing users from creating new templates for label inspection. The error occurs at line 63 in `src/presentation_layer/template_dialog.py` when the `ROISelector` class attempts to bind mouse events to a canvas widget with an invalid path name.

**Impact**: Users cannot create templates, making the Template Management Dialog completely unusable for its primary purpose. No workaround is available.

**Affected Component**: `src/presentation_layer/template_dialog.py` - `ROISelector` class initialization

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN user clicks "Select Recto ROI (Side 1)" button after uploading an image THEN the system crashes with `_tkinter.TclError: bad window path name ".!toplevel.!frame.!frame.!canvas"`

1.2 WHEN user clicks "Select Verso ROI (Side 2)" button after uploading an image THEN the system crashes with `_tkinter.TclError: bad window path name ".!toplevel.!frame.!frame.!canvas"`

1.3 WHEN user clicks "Select Washing Symbols (Optional)" button after uploading an image THEN the system crashes with `_tkinter.TclError: bad window path name ".!toplevel.!frame.!frame.!canvas"`

1.4 WHEN `ROISelector.__init__()` attempts to bind mouse events to canvas THEN the canvas widget path is invalid causing binding to fail

1.5 WHEN canvas binding fails THEN the exception propagates and crashes the dialog without error handling

### Expected Behavior (Correct)

2.1 WHEN user clicks "Select Recto ROI (Side 1)" button after uploading an image THEN the system SHALL create ROISelector successfully and bind mouse events to canvas without crashing

2.2 WHEN user clicks "Select Verso ROI (Side 2)" button after uploading an image THEN the system SHALL create ROISelector successfully and bind mouse events to canvas without crashing

2.3 WHEN user clicks "Select Washing Symbols (Optional)" button after uploading an image THEN the system SHALL create ROISelector successfully and bind mouse events to canvas without crashing

2.4 WHEN `ROISelector.__init__()` attempts to bind mouse events THEN the system SHALL verify canvas widget exists and is valid before binding

2.5 WHEN canvas binding fails THEN the system SHALL handle the error gracefully and display an informative error message to the user

2.6 WHEN ROISelector is successfully created THEN the user SHALL be able to click and drag on the canvas to select rectangular regions

2.7 WHEN user drags mouse on canvas THEN the system SHALL display a red rectangle showing the current selection

2.8 WHEN user releases mouse button THEN the system SHALL capture the ROI coordinates and invoke the callback function

### Unchanged Behavior (Regression Prevention)

3.1 WHEN user uploads an image file THEN the system SHALL CONTINUE TO display the image on canvas successfully

3.2 WHEN user uploads an image file THEN the system SHALL CONTINUE TO enable ROI selection buttons (Recto, Verso, Washing)

3.3 WHEN ROI is successfully selected THEN the system SHALL CONTINUE TO update the ROI status label with dimensions

3.4 WHEN both Recto and Verso ROIs are selected THEN the system SHALL CONTINUE TO enable the "Process" button

3.5 WHEN user clicks "Process" button THEN the system SHALL CONTINUE TO crop images, rotate Recto 180°, and extract OCR text

3.6 WHEN processing completes THEN the system SHALL CONTINUE TO display preview results in the text area

3.7 WHEN user saves template THEN the system SHALL CONTINUE TO save to database with correct ROI coordinates and images

3.8 WHEN ROISelector draws selection rectangle THEN the system SHALL CONTINUE TO use red outline with 2px width

3.9 WHEN ROI selection is smaller than 10x10 pixels THEN the system SHALL CONTINUE TO reject the selection

3.10 WHEN canvas is resized or image is scaled THEN the system SHALL CONTINUE TO adjust ROI coordinates using display_scale factor

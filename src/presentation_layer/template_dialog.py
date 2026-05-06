"""
Template Management Dialog for Cam AI System

This dialog allows users to:
1. Upload label images (JPG, PNG, PDF)
2. Crop ROIs for Recto (Side 1) and Verso (Side 2)
3. Auto-process with rotation and OCR
4. Preview results before saving
5. Save to database

Features:
- Interactive ROI selection with mouse
- Real-time preview
- OCR text extraction
- Auto-rotate Recto 180 degrees
- Washing symbols extraction (optional)
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Optional, Tuple, List
from PIL import Image, ImageTk
import cv2
import numpy as np
from pathlib import Path
import logging

from ..application_layer.template_manager import TemplateManager, ROI
from ..application_layer.configuration_manager import ConfigurationManager
from ..data_layer.database_manager import DatabaseManager


logger = logging.getLogger(__name__)


class ROISelector:
    """
    Interactive ROI selector using mouse
    
    User can click and drag to select rectangular region
    """
    
    def __init__(self, canvas: tk.Canvas, image: np.ndarray, callback=None, image_offset_x=0, image_offset_y=0):
        """
        Initialize ROI selector
        
        Args:
            canvas: Tkinter canvas
            image: Image to display
            callback: Callback function when ROI selected
            image_offset_x: X offset of image top-left corner on canvas (default=0)
            image_offset_y: Y offset of image top-left corner on canvas (default=0)
        """
        # Task 3.1: Add canvas validation before binding
        if not canvas.winfo_exists():
            raise ValueError("Canvas widget is invalid or destroyed. Cannot create ROISelector.")
        
        self.canvas = canvas
        self.image = image
        self.callback = callback
        
        # Task 7.1: Store image offset for coordinate adjustment
        self.image_offset_x = image_offset_x
        self.image_offset_y = image_offset_y
        
        # ROI state
        self.start_x = None
        self.start_y = None
        self.rect_id = None
        self.current_roi: Optional[ROI] = None
        
        # Task 3.2: Add error handling for canvas binding operations
        try:
            # Bind mouse events
            self.canvas.bind("<ButtonPress-1>", self._on_mouse_down)
            self.canvas.bind("<B1-Motion>", self._on_mouse_drag)
            self.canvas.bind("<ButtonRelease-1>", self._on_mouse_up)
        except Exception as e:
            logger.error(f"Failed to bind mouse events to canvas: {e}")
            raise ValueError(f"Failed to bind mouse events to canvas: {e}")
    
    def _on_mouse_down(self, event):
        """Handle mouse button press"""
        # CRITICAL: Check canvas exists before any operation
        if not self.canvas.winfo_exists():
            logger.warning("Canvas no longer exists in _on_mouse_down")
            return
        
        self.start_x = event.x
        self.start_y = event.y
        
        # Delete previous rectangle
        if self.rect_id:
            try:
                self.canvas.delete(self.rect_id)
            except Exception as e:
                logger.warning(f"Failed to delete rectangle: {e}")
    
    def _on_mouse_drag(self, event):
        """Handle mouse drag"""
        # CRITICAL: Check canvas exists before any operation
        if not self.canvas.winfo_exists():
            logger.warning("Canvas no longer exists in _on_mouse_drag")
            return
        
        if self.start_x is None:
            return
        
        # Delete previous rectangle
        if self.rect_id:
            try:
                self.canvas.delete(self.rect_id)
            except Exception as e:
                logger.warning(f"Failed to delete rectangle: {e}")
        
        # Draw new rectangle
        try:
            self.rect_id = self.canvas.create_rectangle(
                self.start_x, self.start_y, event.x, event.y,
                outline="red", width=2
            )
        except Exception as e:
            logger.warning(f"Failed to create rectangle: {e}")
    
    def _on_mouse_up(self, event):
        """Handle mouse button release"""
        # CRITICAL: Check canvas exists before any operation
        if not self.canvas.winfo_exists():
            logger.warning("Canvas no longer exists in _on_mouse_up")
            return
        
        if self.start_x is None:
            return
        
        # Task 7.3: Adjust mouse coordinates by image offset before calculating ROI
        # Convert canvas coordinates to image coordinates
        x1 = min(self.start_x, event.x) - self.image_offset_x
        y1 = min(self.start_y, event.y) - self.image_offset_y
        x2 = max(self.start_x, event.x) - self.image_offset_x
        y2 = max(self.start_y, event.y) - self.image_offset_y
        
        width = x2 - x1
        height = y2 - y1
        
        if width > 10 and height > 10:  # Minimum size
            self.current_roi = ROI(x=int(x1), y=int(y1), width=int(width), height=int(height))
            
            # Call callback
            if self.callback:
                self.callback(self.current_roi)
        
        # Reset
        self.start_x = None
        self.start_y = None
    
    def get_roi(self) -> Optional[ROI]:
        """Get current ROI"""
        return self.current_roi
    
    def clear(self):
        """Clear selection"""
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        self.current_roi = None
        self.start_x = None
        self.start_y = None
    
    def unbind(self):
        """
        Task 3.3: Cleanup method to unbind canvas events
        
        Unbinds all mouse events from the canvas. This should be called
        before creating a new ROISelector instance to prevent overlapping bindings.
        """
        try:
            if self.canvas.winfo_exists():
                self.canvas.unbind("<ButtonPress-1>")
                self.canvas.unbind("<B1-Motion>")
                self.canvas.unbind("<ButtonRelease-1>")
        except Exception as e:
            # Canvas may already be destroyed, ignore errors
            logger.debug(f"Error unbinding canvas events: {e}")


class TemplateManagementDialog:
    """
    Template Management Dialog
    
    Workflow:
    1. Upload image
    2. Select Recto ROI
    3. Select Verso ROI
    4. (Optional) Select washing symbols ROI
    5. Process (auto-rotate, OCR)
    6. Preview results
    7. Save to database
    """
    
    def __init__(self, parent: tk.Tk, config_manager: ConfigurationManager, db_manager: DatabaseManager):
        """
        Initialize dialog
        
        Args:
            parent: Parent window
            config_manager: Configuration manager
            db_manager: Database manager
        """
        self.parent = parent
        self.config_manager = config_manager
        self.db_manager = db_manager
        # CRITICAL FIX: Pass config_manager to enable HybridOCR with Double-Pass
        self.template_manager = TemplateManager(db_manager, config_manager.config.system.templates_dir, config_manager)
        
        # State
        self.source_image: Optional[np.ndarray] = None
        self.source_image_path: Optional[str] = None
        self.recto_roi: Optional[ROI] = None
        self.verso_roi: Optional[ROI] = None
        self.washing_roi: Optional[ROI] = None
        
        # Processed results
        self.recto_image: Optional[np.ndarray] = None
        self.verso_image: Optional[np.ndarray] = None
        self.recto_text: str = ""
        self.verso_text: str = ""
        
        # FAST-TRACK: Store full OCRResult objects for metadata display
        self.recto_ocr_result = None
        self.verso_ocr_result = None
        
        # Create dialog window
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Template Management - Create New Template")
        self.dialog.geometry("1400x800")
        self.dialog.resizable(True, True)
        
        # Create UI
        self._create_ui()
        
        # Center window
        self.dialog.transient(parent)
        self.dialog.grab_set()
    
    def _create_ui(self):
        """Create UI components"""
        # Main container
        main_frame = tk.Frame(self.dialog, bg="#F5F5F5")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Configure grid
        main_frame.columnconfigure(0, weight=2)  # Left: Image display
        main_frame.columnconfigure(1, weight=1)  # Right: Controls
        main_frame.rowconfigure(0, weight=1)
        
        # Left panel: Image display and ROI selection
        self._create_image_panel(main_frame)
        
        # Right panel: Controls and preview
        self._create_control_panel(main_frame)
    
    def _create_image_panel(self, parent: tk.Frame):
        """Create left panel with image display"""
        panel = tk.Frame(parent, bg="white", relief=tk.RAISED, bd=2)
        panel.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        
        # Title
        title = tk.Label(
            panel,
            text="📷 Image & ROI Selection",
            font=("Arial", 16, "bold"),
            bg="white",
            fg="#212121"
        )
        title.pack(pady=10)
        
        # Upload button
        upload_btn = tk.Button(
            panel,
            text="📁 Upload Image/PDF",
            font=("Arial", 12, "bold"),
            bg="#2196F3",
            fg="white",
            padx=20,
            pady=10,
            command=self._on_upload_image,
            cursor="hand2"
        )
        upload_btn.pack(pady=10)
        
        # Canvas for image display
        canvas_frame = tk.Frame(panel, bg="white")
        canvas_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self.image_canvas = tk.Canvas(
            canvas_frame,
            bg="#E0E0E0",
            highlightthickness=1,
            highlightbackground="#BDBDBD"
        )
        self.image_canvas.pack(fill=tk.BOTH, expand=True)
        
        # Instructions
        instructions = tk.Label(
            panel,
            text="Instructions:\n"
                 "1. Upload an image containing both label sides\n"
                 "2. Click 'Select Recto ROI' and drag to select Side 1\n"
                 "3. Click 'Select Verso ROI' and drag to select Side 2\n"
                 "4. (Optional) Select washing symbols ROI\n"
                 "5. Click 'Process' to extract text",
            font=("Arial", 10),
            bg="white",
            fg="#757575",
            justify=tk.LEFT
        )
        instructions.pack(pady=10, padx=10)
    
    def _create_control_panel(self, parent: tk.Frame):
        """Create right panel with controls"""
        panel = tk.Frame(parent, bg="white", relief=tk.RAISED, bd=2)
        panel.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)
        
        # Title
        title = tk.Label(
            panel,
            text="⚙️ Controls & Preview",
            font=("Arial", 16, "bold"),
            bg="white",
            fg="#212121"
        )
        title.pack(pady=10)
        
        # Template name input
        name_frame = tk.Frame(panel, bg="white")
        name_frame.pack(pady=10, padx=20, fill=tk.X)
        
        tk.Label(
            name_frame,
            text="Template Name:",
            font=("Arial", 11),
            bg="white",
            fg="#212121"
        ).pack(anchor=tk.W)
        
        self.name_entry = tk.Entry(
            name_frame,
            font=("Arial", 12),
            width=30
        )
        self.name_entry.pack(fill=tk.X, pady=5)
        
        # ROI selection buttons
        roi_frame = tk.Frame(panel, bg="white")
        roi_frame.pack(pady=10, padx=20, fill=tk.X)
        
        tk.Label(
            roi_frame,
            text="ROI Selection:",
            font=("Arial", 11, "bold"),
            bg="white",
            fg="#212121"
        ).pack(anchor=tk.W, pady=5)
        
        self.recto_btn = tk.Button(
            roi_frame,
            text="Select Recto ROI (Side 1)",
            font=("Arial", 10),
            bg="#4CAF50",
            fg="white",
            state=tk.DISABLED,
            command=self._on_select_recto_roi,
            cursor="hand2"
        )
        self.recto_btn.pack(fill=tk.X, pady=2)
        
        self.verso_btn = tk.Button(
            roi_frame,
            text="Select Verso ROI (Side 2)",
            font=("Arial", 10),
            bg="#4CAF50",
            fg="white",
            state=tk.DISABLED,
            command=self._on_select_verso_roi,
            cursor="hand2"
        )
        self.verso_btn.pack(fill=tk.X, pady=2)
        
        self.washing_btn = tk.Button(
            roi_frame,
            text="Select Washing Symbols (Optional)",
            font=("Arial", 10),
            bg="#FF9800",
            fg="white",
            state=tk.DISABLED,
            command=self._on_select_washing_roi,
            cursor="hand2"
        )
        self.washing_btn.pack(fill=tk.X, pady=2)
        
        # ROI status
        self.roi_status_label = tk.Label(
            roi_frame,
            text="Status: No ROIs selected",
            font=("Arial", 9),
            bg="white",
            fg="#757575"
        )
        self.roi_status_label.pack(anchor=tk.W, pady=5)
        
        # Process button
        self.process_btn = tk.Button(
            panel,
            text="🔄 Process (Rotate & OCR)",
            font=("Arial", 12, "bold"),
            bg="#2196F3",
            fg="white",
            state=tk.DISABLED,
            padx=20,
            pady=10,
            command=self._on_process,
            cursor="hand2"
        )
        self.process_btn.pack(pady=20)
        
        # Preview frame
        preview_frame = tk.Frame(panel, bg="white")
        preview_frame.pack(pady=10, padx=20, fill=tk.BOTH, expand=True)
        
        tk.Label(
            preview_frame,
            text="Preview:",
            font=("Arial", 11, "bold"),
            bg="white",
            fg="#212121"
        ).pack(anchor=tk.W)
        
        # Scrollable text area for OCR results
        text_frame = tk.Frame(preview_frame, bg="white")
        text_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        scrollbar = tk.Scrollbar(text_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.preview_text = tk.Text(
            text_frame,
            font=("Courier", 9),
            height=15,
            wrap=tk.WORD,
            yscrollcommand=scrollbar.set
        )
        self.preview_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.preview_text.yview)
        
        # Save button
        self.save_btn = tk.Button(
            panel,
            text="💾 Save to Database",
            font=("Arial", 12, "bold"),
            bg="#4CAF50",
            fg="white",
            state=tk.DISABLED,
            padx=20,
            pady=10,
            command=self._on_save,
            cursor="hand2"
        )
        self.save_btn.pack(pady=10)
        
        # Close button
        close_btn = tk.Button(
            panel,
            text="❌ Close",
            font=("Arial", 10),
            bg="#F44336",
            fg="white",
            command=self.dialog.destroy,
            cursor="hand2"
        )
        close_btn.pack(pady=5)
    
    def _on_upload_image(self):
        """Handle image upload"""
        filetypes = [
            ("Image files", "*.jpg *.jpeg *.png *.bmp"),
            ("PDF files", "*.pdf"),
            ("All files", "*.*")
        ]
        
        filepath = filedialog.askopenfilename(
            title="Select Label Image",
            filetypes=filetypes
        )
        
        if not filepath:
            return
        
        try:
            # Load image
            if filepath.lower().endswith('.pdf'):
                # TODO: Handle PDF conversion
                messagebox.showwarning("PDF Support", "PDF support coming soon. Please use image files.")
                return
            
            self.source_image = cv2.imread(filepath)
            if self.source_image is None:
                raise ValueError("Cannot load image")
            
            self.source_image_path = filepath
            
            # Display image
            self._display_image(self.source_image)
            
            # Enable ROI selection buttons
            self.recto_btn.config(state=tk.NORMAL)
            self.verso_btn.config(state=tk.NORMAL)
            self.washing_btn.config(state=tk.NORMAL)
            
            # Reset state
            self.recto_roi = None
            self.verso_roi = None
            self.washing_roi = None
            self._update_roi_status()
            
            messagebox.showinfo("Success", f"Image loaded successfully!\nSize: {self.source_image.shape[1]}x{self.source_image.shape[0]}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load image:\n{str(e)}")
    
    def _display_image(self, image: np.ndarray):
        """Display image on canvas"""
        # Convert BGR to RGB
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # Resize to fit canvas
        canvas_width = self.image_canvas.winfo_width()
        canvas_height = self.image_canvas.winfo_height()
        
        if canvas_width <= 1 or canvas_height <= 1:
            canvas_width = 800
            canvas_height = 600
        
        # Calculate scale
        scale_w = canvas_width / image.shape[1]
        scale_h = canvas_height / image.shape[0]
        scale = min(scale_w, scale_h, 1.0)  # Don't upscale
        
        new_width = int(image.shape[1] * scale)
        new_height = int(image.shape[0] * scale)
        
        # Task 7.2: Calculate and store image offset (top-left corner position on canvas)
        self.image_offset_x = (canvas_width - new_width) // 2
        self.image_offset_y = (canvas_height - new_height) // 2
        
        # Resize
        resized = cv2.resize(image_rgb, (new_width, new_height))
        
        # Convert to PhotoImage
        pil_image = Image.fromarray(resized)
        self.photo_image = ImageTk.PhotoImage(pil_image)
        
        # Display
        self.image_canvas.delete("all")
        self.image_canvas.create_image(
            canvas_width // 2,
            canvas_height // 2,
            image=self.photo_image,
            anchor=tk.CENTER
        )
        
        # Store scale for ROI calculation
        self.display_scale = scale
    
    def _on_select_recto_roi(self):
        """Handle Recto ROI selection"""
        if self.source_image is None:
            return
        
        # FAST-TRACK FIX: Force canvas to update before creating ROISelector
        self.image_canvas.update_idletasks()
        
        # Canvas existence check - safe exit without error dialog
        if not self.image_canvas.winfo_exists():
            logger.warning("Canvas widget destroyed, cannot select ROI")
            return
        
        messagebox.showinfo(
            "Select Recto ROI",
            "Click and drag on the image to select the Recto (Side 1) region.\n\n"
            "This will be automatically rotated 180 degrees."
        )
        
        # Task 6.2: Clean up previous ROISelector before creating new one
        if hasattr(self, 'roi_selector') and self.roi_selector is not None:
            self.roi_selector.unbind()
        
        # Task 7.4: Pass image offset parameters when creating ROISelector
        # Initialize offset to 0 if not set
        image_offset_x = getattr(self, 'image_offset_x', 0)
        image_offset_y = getattr(self, 'image_offset_y', 0)
        
        # Create ROI selector
        self.roi_selector = ROISelector(
            self.image_canvas,
            self.source_image,
            callback=self._on_recto_roi_selected,
            image_offset_x=image_offset_x,
            image_offset_y=image_offset_y
        )
    
    def _on_recto_roi_selected(self, roi: ROI):
        """Callback when Recto ROI selected"""
        # Adjust for display scale
        self.recto_roi = ROI(
            x=int(roi.x / self.display_scale),
            y=int(roi.y / self.display_scale),
            width=int(roi.width / self.display_scale),
            height=int(roi.height / self.display_scale)
        )
        
        self._update_roi_status()
        messagebox.showinfo("Success", f"Recto ROI selected: {self.recto_roi.width}x{self.recto_roi.height}")
    
    def _on_select_verso_roi(self):
        """Handle Verso ROI selection"""
        if self.source_image is None:
            return
        
        # FAST-TRACK FIX: Force canvas to update before creating ROISelector
        self.image_canvas.update_idletasks()
        
        # Canvas existence check - safe exit without error dialog
        if not self.image_canvas.winfo_exists():
            logger.warning("Canvas widget destroyed, cannot select ROI")
            return
        
        messagebox.showinfo(
            "Select Verso ROI",
            "Click and drag on the image to select the Verso (Side 2) region."
        )
        
        # Task 6.2: Clean up previous ROISelector before creating new one
        if hasattr(self, 'roi_selector') and self.roi_selector is not None:
            self.roi_selector.unbind()
        
        # Task 7.4: Pass image offset parameters when creating ROISelector
        # Initialize offset to 0 if not set
        image_offset_x = getattr(self, 'image_offset_x', 0)
        image_offset_y = getattr(self, 'image_offset_y', 0)
        
        # Create ROI selector
        self.roi_selector = ROISelector(
            self.image_canvas,
            self.source_image,
            callback=self._on_verso_roi_selected,
            image_offset_x=image_offset_x,
            image_offset_y=image_offset_y
        )
    
    def _on_verso_roi_selected(self, roi: ROI):
        """Callback when Verso ROI selected"""
        # Adjust for display scale
        self.verso_roi = ROI(
            x=int(roi.x / self.display_scale),
            y=int(roi.y / self.display_scale),
            width=int(roi.width / self.display_scale),
            height=int(roi.height / self.display_scale)
        )
        
        self._update_roi_status()
        messagebox.showinfo("Success", f"Verso ROI selected: {self.verso_roi.width}x{self.verso_roi.height}")
    
    def _on_select_washing_roi(self):
        """Handle washing symbols ROI selection"""
        if self.source_image is None:
            return
        
        # FAST-TRACK FIX: Force canvas to update before creating ROISelector
        self.image_canvas.update_idletasks()
        
        # Canvas existence check - safe exit without error dialog
        if not self.image_canvas.winfo_exists():
            logger.warning("Canvas widget destroyed, cannot select ROI")
            return
        
        messagebox.showinfo(
            "Select Washing Symbols ROI",
            "Click and drag on the image to select the washing symbols region.\n\n"
            "This is optional."
        )
        
        # Task 6.2: Clean up previous ROISelector before creating new one
        if hasattr(self, 'roi_selector') and self.roi_selector is not None:
            self.roi_selector.unbind()
        
        # Task 7.4: Pass image offset parameters when creating ROISelector
        # Initialize offset to 0 if not set
        image_offset_x = getattr(self, 'image_offset_x', 0)
        image_offset_y = getattr(self, 'image_offset_y', 0)
        
        # Create ROI selector
        self.roi_selector = ROISelector(
            self.image_canvas,
            self.source_image,
            callback=self._on_washing_roi_selected,
            image_offset_x=image_offset_x,
            image_offset_y=image_offset_y
        )
    
    def _on_washing_roi_selected(self, roi: ROI):
        """Callback when washing symbols ROI selected"""
        # Adjust for display scale
        self.washing_roi = ROI(
            x=int(roi.x / self.display_scale),
            y=int(roi.y / self.display_scale),
            width=int(roi.width / self.display_scale),
            height=int(roi.height / self.display_scale)
        )
        
        self._update_roi_status()
        messagebox.showinfo("Success", f"Washing symbols ROI selected: {self.washing_roi.width}x{self.washing_roi.height}")
    
    def _update_roi_status(self):
        """Update ROI status label"""
        status_parts = []
        
        if self.recto_roi:
            status_parts.append(f"✓ Recto: {self.recto_roi.width}x{self.recto_roi.height}")
        else:
            status_parts.append("✗ Recto: Not selected")
        
        if self.verso_roi:
            status_parts.append(f"✓ Verso: {self.verso_roi.width}x{self.verso_roi.height}")
        else:
            status_parts.append("✗ Verso: Not selected")
        
        if self.washing_roi:
            status_parts.append(f"✓ Washing: {self.washing_roi.width}x{self.washing_roi.height}")
        
        self.roi_status_label.config(text="\n".join(status_parts))
        
        # Enable process button if both ROIs selected
        if self.recto_roi and self.verso_roi:
            self.process_btn.config(state=tk.NORMAL)
        else:
            self.process_btn.config(state=tk.DISABLED)
    
    def _on_process(self):
        """Handle process button click"""
        if not self.recto_roi or not self.verso_roi:
            messagebox.showwarning("Warning", "Please select both Recto and Verso ROIs first")
            return
        
        try:
            # Show processing message
            self.process_btn.config(text="⏳ Processing...", state=tk.DISABLED)
            self.dialog.update()
            
            # Crop Recto
            recto_image = self.source_image[
                self.recto_roi.y:self.recto_roi.y+self.recto_roi.height,
                self.recto_roi.x:self.recto_roi.x+self.recto_roi.width
            ]
            
            # Rotate Recto 180 degrees
            self.recto_image = cv2.rotate(recto_image, cv2.ROTATE_180)
            
            # Crop Verso
            self.verso_image = self.source_image[
                self.verso_roi.y:self.verso_roi.y+self.verso_roi.height,
                self.verso_roi.x:self.verso_roi.x+self.verso_roi.width
            ]
            
            # FAST-TRACK: Extract OCR with full OCRResult objects and side parameter
            logger.info("=" * 60)
            logger.info("STARTING OCR EXTRACTION")
            logger.info("=" * 60)
            
            self.recto_ocr_result = self.template_manager._extract_text_ocr(self.recto_image, side="RECTO")
            self.verso_ocr_result = self.template_manager._extract_text_ocr(self.verso_image, side="VERSO")
            
            # Extract text strings for backward compatibility
            self.recto_text = self.recto_ocr_result.full_text if self.recto_ocr_result.success else ""
            self.verso_text = self.verso_ocr_result.full_text if self.verso_ocr_result.success else ""
            
            logger.info("=" * 60)
            logger.info("OCR EXTRACTION COMPLETE")
            logger.info("=" * 60)
            
            # Display preview
            self._display_preview()
            
            # Enable save button
            self.save_btn.config(state=tk.NORMAL)
            
            # Reset process button
            self.process_btn.config(text="🔄 Process (Rotate & OCR)", state=tk.NORMAL)
            
            messagebox.showinfo("Success", "Processing complete! Review the preview and click 'Save to Database'.")
            
        except Exception as e:
            self.process_btn.config(text="🔄 Process (Rotate & OCR)", state=tk.NORMAL)
            messagebox.showerror("Error", f"Processing failed:\n{str(e)}")
    
    def _display_preview(self):
        """Display processing results in preview with OCR transparency"""
        self.preview_text.delete(1.0, tk.END)
        
        # Helper function to format OCR metadata
        def format_ocr_info(ocr_result, image_shape):
            """Format OCR metadata for display with full transparency"""
            if not ocr_result or not ocr_result.success:
                return "❌ OCR Failed\n"
            
            info_lines = []
            
            # Original size (from OCRResult)
            if ocr_result.original_image_shape:
                orig_h, orig_w = ocr_result.original_image_shape
                info_lines.append(f"📐 Original Size: {orig_w}x{orig_h}")
            else:
                info_lines.append(f"📐 Original Size: {image_shape[1]}x{image_shape[0]}")
            
            # Processed size and upscale ratio (from OCRResult)
            if ocr_result.processed_image_shape:
                proc_h, proc_w = ocr_result.processed_image_shape
                info_lines.append(f"🔍 Processed Size: {proc_w}x{proc_h}")
                
                # Calculate upscale ratio
                if ocr_result.original_image_shape:
                    orig_h, orig_w = ocr_result.original_image_shape
                    scale_w = proc_w / orig_w
                    scale_h = proc_h / orig_h
                    info_lines.append(f"📊 Upscale Ratio: {scale_w:.1f}x (width), {scale_h:.1f}x (height)")
                else:
                    info_lines.append(f"📊 Upscale Ratio: N/A")
            else:
                info_lines.append(f"🔍 Processed Size: N/A")
                info_lines.append(f"📊 Upscale Ratio: N/A")
            
            # OCR Mode detection
            if ocr_result.language_detected == 'multilingual_double_pass':
                info_lines.append(f"🔄 Mode: Double-Pass (EasyOCR + Tesseract)")
            elif ocr_result.language_detected:
                info_lines.append(f"🔄 Mode: Single-Pass ({ocr_result.language_detected})")
            else:
                info_lines.append(f"🔄 Mode: Single-Pass")
            
            # Processing time
            info_lines.append(f"⏱️  Processing Time: {ocr_result.processing_time:.3f}s")
            
            # Confidence score
            if ocr_result.regions:
                avg_conf = sum(r.confidence for r in ocr_result.regions) / len(ocr_result.regions)
                info_lines.append(f"✅ Confidence: {avg_conf*100:.1f}%")
            
            return "\n".join(info_lines)
        
        preview_content = f"""
╔══════════════════════════════════════════════════════════╗
║                    PROCESSING RESULTS                     ║
╚══════════════════════════════════════════════════════════╝

📄 RECTO (Side 1) - Rotated 180°
{'─' * 60}
{format_ocr_info(self.recto_ocr_result, self.recto_image.shape)}

📝 Text Length: {len(self.recto_text)} characters

Extracted Text:
{self.recto_text if self.recto_text else '(No text detected)'}

{'─' * 60}

📄 VERSO (Side 2)
{'─' * 60}
{format_ocr_info(self.verso_ocr_result, self.verso_image.shape)}

📝 Text Length: {len(self.verso_text)} characters

Extracted Text:
{self.verso_text if self.verso_text else '(No text detected)'}

{'─' * 60}

✓ Ready to save to database
"""
        
        self.preview_text.insert(1.0, preview_content)
    
    def _on_save(self):
        """Handle save button click"""
        # Validate template name
        template_name = self.name_entry.get().strip()
        if not template_name:
            messagebox.showwarning("Warning", "Please enter a template name")
            return
        
        # Confirm save
        if not messagebox.askyesno(
            "Confirm Save",
            f"Save template '{template_name}' to database?\n\n"
            f"Recto text: {len(self.recto_text)} chars\n"
            f"Verso text: {len(self.verso_text)} chars"
        ):
            return
        
        try:
            # Show saving message
            self.save_btn.config(text="💾 Saving...", state=tk.DISABLED)
            self.dialog.update()
            
            # Create template using TemplateManager
            template_id = self.template_manager.create_from_image(
                template_name=template_name,
                source_image_path=self.source_image_path,
                recto_roi=self.recto_roi,
                verso_roi=self.verso_roi,
                washing_symbols_roi=self.washing_roi,
                auto_rotate_recto=True
            )
            
            messagebox.showinfo(
                "Success",
                f"Template saved successfully!\n\n"
                f"Template ID: {template_id}\n"
                f"Name: {template_name}"
            )
            
            # Close dialog
            self.dialog.destroy()
            
        except Exception as e:
            self.save_btn.config(text="💾 Save to Database", state=tk.NORMAL)
            messagebox.showerror("Error", f"Failed to save template:\n{str(e)}")


def open_template_dialog(parent: tk.Tk, config_manager: ConfigurationManager, db_manager: DatabaseManager):
    """
    Open template management dialog
    
    Args:
        parent: Parent window
        config_manager: Configuration manager
        db_manager: Database manager
    """
    dialog = TemplateManagementDialog(parent, config_manager, db_manager)
    parent.wait_window(dialog.dialog)

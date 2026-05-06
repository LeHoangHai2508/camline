"""
Main Window for Cam AI Dual-Camera Label Inspection System

This module implements the Tkinter-based GUI with:
- Left Panel: Camera previews (Upper & Lower)
- Center Panel: Control panel (Trigger button, Template selection)
- Right Panel: Results display (OK/NG status, scores, timing)

Threading:
- UI runs on main thread
- Image processing runs on worker threads
- Queue-based communication between threads
"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Optional, Dict, Any
import threading
import queue
from datetime import datetime
from PIL import Image, ImageTk
import cv2
import numpy as np

# Import application layer components
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from src.application_layer.configuration_manager import ConfigurationManager
from src.application_layer.inspection_controller import InspectionController
from src.data_layer.database_manager import DatabaseManager


class MainWindow:
    """
    Main application window for the inspection system.
    
    Layout:
    ┌─────────────────────────────────────────────────────────────┐
    │                         Title Bar                            │
    ├──────────────┬──────────────────┬──────────────────────────┤
    │              │                  │                          │
    │   Camera     │   Control Panel  │    Results Panel         │
    │   Previews   │                  │                          │
    │              │  - Template      │  - OK/NG Status (Large)  │
    │  ┌────────┐  │    Dropdown      │  - OCR Scores            │
    │  │ Upper  │  │  - Trigger Btn   │  - Pattern Scores        │
    │  │ Camera │  │  - Config Btn    │  - Processing Time       │
    │  └────────┘  │                  │  - Failure Reasons       │
    │              │                  │                          │
    │  ┌────────┐  │                  │                          │
    │  │ Lower  │  │                  │                          │
    │  │ Camera │  │                  │                          │
    │  └────────┘  │                  │                          │
    │              │                  │                          │
    └──────────────┴──────────────────┴──────────────────────────┘
    """
    
    def __init__(self, root: tk.Tk):
        """
        Initialize the main window.
        
        Args:
            root: Tkinter root window
        """
        self.root = root
        
        # Load configuration
        self.config_manager = ConfigurationManager()
        self.config = self.config_manager.config
        
        # Initialize components
        self.db_manager = DatabaseManager(self.config.system.database_path)
        self.inspection_controller: Optional[InspectionController] = None
        
        # Threading components
        self.inspection_thread: Optional[threading.Thread] = None
        self.result_queue = queue.Queue()
        self.preview_queue = queue.Queue()
        self.is_running = False
        self.preview_active = False
        
        # UI state
        self.current_template_id: Optional[int] = None
        self.templates: Dict[str, int] = {}  # name -> id mapping
        
        # Setup window
        self._setup_window()
        
        # Create UI components
        self._create_ui()
        
        # Load templates from database
        self._load_templates()
        
        # Start preview update loop
        self._start_preview_loop()
        
        # Start result queue processing
        self._process_result_queue()
    
    def _setup_window(self):
        """Configure main window properties."""
        ui_config = self.config.ui
        
        # Window title and size
        self.root.title(ui_config.window.title)
        self.root.geometry(f"{ui_config.window.width}x{ui_config.window.height}")
        
        if ui_config.window.resizable:
            self.root.resizable(True, True)
        else:
            self.root.resizable(False, False)
        
        # Window background color
        self.root.configure(bg=ui_config.colors.background)
        
        # Handle window close event
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)
    
    def _create_ui(self):
        """Create all UI components."""
        # Main container with 3 columns
        main_frame = tk.Frame(self.root, bg=self.config.ui.colors.background)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Configure grid weights for responsive layout
        main_frame.columnconfigure(0, weight=1)  # Left panel
        main_frame.columnconfigure(1, weight=1)  # Center panel
        main_frame.columnconfigure(2, weight=2)  # Right panel (wider)
        main_frame.rowconfigure(0, weight=1)
        
        # Create three main panels
        self._create_camera_panel(main_frame)
        self._create_control_panel(main_frame)
        self._create_results_panel(main_frame)
    
    def _create_camera_panel(self, parent: tk.Frame):
        """
        Create left panel with camera previews.
        
        Args:
            parent: Parent frame
        """
        panel = tk.Frame(parent, bg=self.config.ui.colors.panel_background, relief=tk.RAISED, bd=2)
        panel.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        
        # Panel title
        title = tk.Label(
            panel,
            text="📹 Camera Previews",
            font=tuple(self.config.ui.fonts.title),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_primary
        )
        title.pack(pady=10)
        
        # Upper camera preview
        upper_frame = self._create_camera_preview_frame(panel, "Upper Camera")
        upper_frame.pack(pady=10, padx=10)
        self.upper_preview_label = upper_frame.winfo_children()[1]  # Get the image label
        
        # Lower camera preview
        lower_frame = self._create_camera_preview_frame(panel, "Lower Camera")
        lower_frame.pack(pady=10, padx=10)
        self.lower_preview_label = lower_frame.winfo_children()[1]  # Get the image label
        
        # Camera status indicators
        status_frame = tk.Frame(panel, bg=self.config.ui.colors.panel_background)
        status_frame.pack(pady=10)
        
        self.upper_status_label = tk.Label(
            status_frame,
            text="● Upper: Disconnected",
            font=tuple(self.config.ui.fonts.label),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_secondary
        )
        self.upper_status_label.pack()
        
        self.lower_status_label = tk.Label(
            status_frame,
            text="● Lower: Disconnected",
            font=tuple(self.config.ui.fonts.label),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_secondary
        )
        self.lower_status_label.pack()
    
    def _create_camera_preview_frame(self, parent: tk.Frame, title: str) -> tk.Frame:
        """
        Create a single camera preview frame.
        
        Args:
            parent: Parent frame
            title: Camera title
            
        Returns:
            Frame containing the preview
        """
        frame = tk.Frame(parent, bg=self.config.ui.colors.panel_background)
        
        # Title
        label = tk.Label(
            frame,
            text=title,
            font=tuple(self.config.ui.fonts.label),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_primary
        )
        label.pack()
        
        # Preview canvas
        preview_width = self.config.ui.camera_preview.width
        preview_height = self.config.ui.camera_preview.height
        
        preview_label = tk.Label(
            frame,
            bg="black",
            width=preview_width,
            height=preview_height,
            relief=tk.SOLID,
            borderwidth=self.config.ui.camera_preview.border_width
        )
        preview_label.pack()
        
        # Placeholder image
        placeholder = self._create_placeholder_image(preview_width, preview_height, title)
        preview_label.configure(image=placeholder)
        preview_label.image = placeholder  # Keep reference
        
        return frame
    
    def _create_placeholder_image(self, width: int, height: int, text: str) -> ImageTk.PhotoImage:
        """
        Create a placeholder image for camera preview.
        
        Args:
            width: Image width
            height: Image height
            text: Text to display
            
        Returns:
            PhotoImage object
        """
        # Create blank image
        img = np.zeros((height, width, 3), dtype=np.uint8)
        img[:] = (50, 50, 50)  # Dark gray
        
        # Add text
        font = cv2.FONT_HERSHEY_SIMPLEX
        text_size = cv2.getTextSize(text, font, 1, 2)[0]
        text_x = (width - text_size[0]) // 2
        text_y = (height + text_size[1]) // 2
        cv2.putText(img, text, (text_x, text_y), font, 1, (200, 200, 200), 2)
        
        # Convert to PhotoImage
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img_pil = Image.fromarray(img_rgb)
        return ImageTk.PhotoImage(img_pil)
    
    def _create_control_panel(self, parent: tk.Frame):
        """
        Create center panel with controls.
        
        Args:
            parent: Parent frame
        """
        panel = tk.Frame(parent, bg=self.config.ui.colors.panel_background, relief=tk.RAISED, bd=2)
        panel.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)
        
        # Panel title
        title = tk.Label(
            panel,
            text="🎛️ Control Panel",
            font=tuple(self.config.ui.fonts.title),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_primary
        )
        title.pack(pady=20)
        
        # Template selection
        template_frame = tk.Frame(panel, bg=self.config.ui.colors.panel_background)
        template_frame.pack(pady=20, padx=20, fill=tk.X)
        
        tk.Label(
            template_frame,
            text="Select Template:",
            font=tuple(self.config.ui.fonts.label),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_primary
        ).pack(anchor=tk.W)
        
        self.template_var = tk.StringVar()
        self.template_dropdown = ttk.Combobox(
            template_frame,
            textvariable=self.template_var,
            state="readonly",
            font=tuple(self.config.ui.fonts.label),
            width=30
        )
        self.template_dropdown.pack(pady=5, fill=tk.X)
        self.template_dropdown.bind("<<ComboboxSelected>>", self._on_template_selected)
        
        # Trigger button
        self.trigger_button = tk.Button(
            panel,
            text="🚀 START INSPECTION",
            font=tuple(self.config.ui.fonts.button),
            bg=self.config.ui.colors.button_primary,
            fg="white",
            activebackground=self.config.ui.colors.button_hover,
            activeforeground="white",
            relief=tk.RAISED,
            bd=3,
            padx=20,
            pady=15,
            command=self._on_trigger_inspection,
            cursor="hand2"
        )
        self.trigger_button.pack(pady=30)
        
        # Configuration button
        config_button = tk.Button(
            panel,
            text="⚙️ Configuration",
            font=tuple(self.config.ui.fonts.label),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_primary,
            relief=tk.FLAT,
            command=self._on_open_config,
            cursor="hand2"
        )
        config_button.pack(pady=10)
        
        # Template management button
        template_mgmt_button = tk.Button(
            panel,
            text="📋 Manage Templates",
            font=tuple(self.config.ui.fonts.label),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_primary,
            relief=tk.FLAT,
            command=self._on_manage_templates,
            cursor="hand2"
        )
        template_mgmt_button.pack(pady=10)
        
        # System info
        info_frame = tk.Frame(panel, bg=self.config.ui.colors.panel_background)
        info_frame.pack(side=tk.BOTTOM, pady=20)
        
        tk.Label(
            info_frame,
            text=f"System: {self.config.system.name}",
            font=("Arial", 9),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_secondary
        ).pack()
        
        tk.Label(
            info_frame,
            text=f"Version: {self.config.system.version}",
            font=("Arial", 9),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_secondary
        ).pack()
    
    def _create_results_panel(self, parent: tk.Frame):
        """
        Create right panel with results display.
        
        Args:
            parent: Parent frame
        """
        panel = tk.Frame(parent, bg=self.config.ui.colors.panel_background, relief=tk.RAISED, bd=2)
        panel.grid(row=0, column=2, sticky="nsew", padx=5, pady=5)
        
        # Panel title
        title = tk.Label(
            panel,
            text="📊 Inspection Results",
            font=tuple(self.config.ui.fonts.title),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_primary
        )
        title.pack(pady=20)
        
        # Large OK/NG status display
        self.status_label = tk.Label(
            panel,
            text="READY",
            font=tuple(self.config.ui.fonts.status_large),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_secondary
        )
        self.status_label.pack(pady=30)
        
        # Results details frame
        details_frame = tk.Frame(panel, bg=self.config.ui.colors.panel_background)
        details_frame.pack(pady=20, padx=20, fill=tk.BOTH, expand=True)
        
        # Upper camera results
        self._create_camera_result_section(details_frame, "Upper Camera", "upper")
        
        # Separator
        ttk.Separator(details_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=15)
        
        # Lower camera results
        self._create_camera_result_section(details_frame, "Lower Camera", "lower")
        
        # Separator
        ttk.Separator(details_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=15)
        
        # Processing time
        time_frame = tk.Frame(details_frame, bg=self.config.ui.colors.panel_background)
        time_frame.pack(fill=tk.X, pady=5)
        
        tk.Label(
            time_frame,
            text="⏱️ Processing Time:",
            font=tuple(self.config.ui.fonts.label),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_primary
        ).pack(side=tk.LEFT)
        
        self.time_value_label = tk.Label(
            time_frame,
            text="-- ms",
            font=tuple(self.config.ui.fonts.value),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_secondary
        )
        self.time_value_label.pack(side=tk.RIGHT)
        
        # Failure reasons (initially hidden)
        self.failure_frame = tk.Frame(details_frame, bg=self.config.ui.colors.panel_background)
        self.failure_frame.pack(fill=tk.X, pady=10)
        
        self.failure_label = tk.Label(
            self.failure_frame,
            text="",
            font=tuple(self.config.ui.fonts.label),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.ng_status,
            wraplength=400,
            justify=tk.LEFT
        )
        self.failure_label.pack()
    
    def _create_camera_result_section(self, parent: tk.Frame, title: str, prefix: str):
        """
        Create result section for one camera.
        
        Args:
            parent: Parent frame
            title: Section title
            prefix: Prefix for label names (upper/lower)
        """
        section = tk.Frame(parent, bg=self.config.ui.colors.panel_background)
        section.pack(fill=tk.X, pady=5)
        
        # Section title
        tk.Label(
            section,
            text=title,
            font=tuple(self.config.ui.fonts.label),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_primary
        ).pack(anchor=tk.W)
        
        # OCR similarity
        ocr_frame = tk.Frame(section, bg=self.config.ui.colors.panel_background)
        ocr_frame.pack(fill=tk.X, pady=2)
        
        tk.Label(
            ocr_frame,
            text="  OCR Similarity:",
            font=("Arial", 11),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_secondary
        ).pack(side=tk.LEFT)
        
        ocr_label = tk.Label(
            ocr_frame,
            text="--",
            font=("Arial", 11, "bold"),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_secondary
        )
        ocr_label.pack(side=tk.RIGHT)
        setattr(self, f"{prefix}_ocr_label", ocr_label)
        
        # Pattern match
        pattern_frame = tk.Frame(section, bg=self.config.ui.colors.panel_background)
        pattern_frame.pack(fill=tk.X, pady=2)
        
        tk.Label(
            pattern_frame,
            text="  Pattern Match:",
            font=("Arial", 11),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_secondary
        ).pack(side=tk.LEFT)
        
        pattern_label = tk.Label(
            pattern_frame,
            text="--",
            font=("Arial", 11, "bold"),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_secondary
        )
        pattern_label.pack(side=tk.RIGHT)
        setattr(self, f"{prefix}_pattern_label", pattern_label)
        
        # Status
        status_frame = tk.Frame(section, bg=self.config.ui.colors.panel_background)
        status_frame.pack(fill=tk.X, pady=2)
        
        tk.Label(
            status_frame,
            text="  Status:",
            font=("Arial", 11),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_secondary
        ).pack(side=tk.LEFT)
        
        status_label = tk.Label(
            status_frame,
            text="--",
            font=("Arial", 11, "bold"),
            bg=self.config.ui.colors.panel_background,
            fg=self.config.ui.colors.text_secondary
        )
        status_label.pack(side=tk.RIGHT)
        setattr(self, f"{prefix}_status_label", status_label)
    
    def _load_templates(self):
        """Load templates from database and populate dropdown."""
        try:
            with self.db_manager.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT template_id, template_name FROM templates WHERE active = 1 ORDER BY template_name")
                rows = cursor.fetchall()
                
                self.templates = {row[1]: row[0] for row in rows}
                template_names = list(self.templates.keys())
                
                if template_names:
                    self.template_dropdown['values'] = template_names
                    self.template_dropdown.current(0)
                    self._on_template_selected(None)
                else:
                    self.template_dropdown['values'] = ["No templates available"]
                    self.trigger_button.config(state=tk.DISABLED)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load templates: {str(e)}")
    
    def _on_template_selected(self, event):
        """Handle template selection."""
        template_name = self.template_var.get()
        if template_name in self.templates:
            self.current_template_id = self.templates[template_name]
            self.trigger_button.config(state=tk.NORMAL)
    
    def _on_trigger_inspection(self):
        """Handle inspection trigger button click."""
        if not self.current_template_id:
            messagebox.showwarning("Warning", "Please select a template first")
            return
        
        if self.is_running:
            messagebox.showinfo("Info", "Inspection already in progress")
            return
        
        # Disable trigger button
        self.trigger_button.config(state=tk.DISABLED, text="⏳ PROCESSING...")
        self.status_label.config(text="PROCESSING...", fg=self.config.ui.colors.warning)
        
        # Clear previous results
        self._clear_results()
        
        # Start inspection in worker thread
        self.is_running = True
        self.inspection_thread = threading.Thread(
            target=self._run_inspection_worker,
            args=(self.current_template_id,),
            daemon=True
        )
        self.inspection_thread.start()
    
    def _run_inspection_worker(self, template_id: int):
        """
        Worker thread function to run inspection.
        
        Args:
            template_id: Template ID to use for inspection
        """
        try:
            # Initialize controller if not already done
            if not self.inspection_controller:
                self.inspection_controller = InspectionController(
                    config_manager=self.config_manager,
                    db_manager=self.db_manager
                )
            
            # Run inspection
            result = self.inspection_controller.start_inspection(template_id)
            
            # Put result in queue for UI thread to process
            self.result_queue.put(("success", result))
            
        except Exception as e:
            # Put error in queue
            self.result_queue.put(("error", str(e)))
        
        finally:
            self.is_running = False
    
    def _process_result_queue(self):
        """Process results from worker thread (runs on UI thread)."""
        try:
            while True:
                status, data = self.result_queue.get_nowait()
                
                if status == "success":
                    self._display_result(data)
                elif status == "error":
                    self._display_error(data)
                
        except queue.Empty:
            pass
        
        # Schedule next check
        self.root.after(100, self._process_result_queue)
    
    def _display_result(self, result):
        """
        Display inspection result in UI.
        
        Args:
            result: InspectionResult object
        """
        # Update main status
        if result.final_ok:
            self.status_label.config(text="✓ OK", fg=self.config.ui.colors.ok_status)
        else:
            self.status_label.config(text="✗ NG", fg=self.config.ui.colors.ng_status)
        
        # Update upper camera results
        self._update_camera_results("upper", result.upper_result)
        
        # Update lower camera results
        self._update_camera_results("lower", result.lower_result)
        
        # Update processing time
        time_color = self.config.ui.colors.ok_status if result.total_time_ms < 1000 else self.config.ui.colors.warning
        self.time_value_label.config(text=f"{result.total_time_ms:.0f} ms", fg=time_color)
        
        # Update failure reasons
        if result.failure_reasons:
            failure_text = "⚠️ Failure Reasons:\n" + "\n".join(f"  • {reason}" for reason in result.failure_reasons)
            self.failure_label.config(text=failure_text)
        else:
            self.failure_label.config(text="")
        
        # Re-enable trigger button
        self.trigger_button.config(state=tk.NORMAL, text="🚀 START INSPECTION")
    
    def _update_camera_results(self, prefix: str, camera_result):
        """
        Update camera-specific results.
        
        Args:
            prefix: Camera prefix (upper/lower)
            camera_result: CameraSideResult object
        """
        # OCR similarity
        ocr_label = getattr(self, f"{prefix}_ocr_label")
        ocr_score = camera_result.ocr_similarity * 100
        ocr_color = self.config.ui.colors.ok_status if camera_result.ocr_ok else self.config.ui.colors.ng_status
        ocr_label.config(text=f"{ocr_score:.1f}%", fg=ocr_color)
        
        # Pattern match
        pattern_label = getattr(self, f"{prefix}_pattern_label")
        pattern_score = camera_result.pattern_score * 100
        pattern_color = self.config.ui.colors.ok_status if camera_result.pattern_ok else self.config.ui.colors.ng_status
        pattern_label.config(text=f"{pattern_score:.1f}%", fg=pattern_color)
        
        # Overall status
        status_label = getattr(self, f"{prefix}_status_label")
        if camera_result.overall_ok:
            status_label.config(text="✓ OK", fg=self.config.ui.colors.ok_status)
        else:
            status_label.config(text="✗ NG", fg=self.config.ui.colors.ng_status)
    
    def _display_error(self, error_message: str):
        """
        Display error message.
        
        Args:
            error_message: Error message to display
        """
        self.status_label.config(text="ERROR", fg=self.config.ui.colors.ng_status)
        messagebox.showerror("Inspection Error", f"Failed to run inspection:\n{error_message}")
        
        # Re-enable trigger button
        self.trigger_button.config(state=tk.NORMAL, text="🚀 START INSPECTION")
    
    def _clear_results(self):
        """Clear all result displays."""
        # Clear camera results
        for prefix in ["upper", "lower"]:
            getattr(self, f"{prefix}_ocr_label").config(text="--", fg=self.config.ui.colors.text_secondary)
            getattr(self, f"{prefix}_pattern_label").config(text="--", fg=self.config.ui.colors.text_secondary)
            getattr(self, f"{prefix}_status_label").config(text="--", fg=self.config.ui.colors.text_secondary)
        
        # Clear time and failure reasons
        self.time_value_label.config(text="-- ms", fg=self.config.ui.colors.text_secondary)
        self.failure_label.config(text="")
    
    def _start_preview_loop(self):
        """Start camera preview update loop (placeholder for now)."""
        # TODO: Implement camera preview updates
        # This will be implemented in Task 10.2
        pass
    
    def _on_open_config(self):
        """Handle configuration button click."""
        messagebox.showinfo("Configuration", "Configuration dialog will be implemented in next phase")
    
    def _on_manage_templates(self):
        """Handle template management button click."""
        from .template_dialog import open_template_dialog
        
        try:
            # Open template management dialog
            open_template_dialog(self.root, self.config_manager, self.db_manager)
            
            # Reload templates after dialog closes
            self._load_templates()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open template management:\n{str(e)}")
    
    def _on_closing(self):
        """Handle window close event."""
        if self.is_running:
            if not messagebox.askokcancel("Quit", "Inspection in progress. Are you sure you want to quit?"):
                return
        
        # Cleanup
        self.preview_active = False
        
        if self.inspection_controller:
            # TODO: Add cleanup method to InspectionController
            pass
        
        self.root.destroy()


def main():
    """Main entry point for the application."""
    root = tk.Tk()
    app = MainWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()

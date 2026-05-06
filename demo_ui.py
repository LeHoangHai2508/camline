"""
Demo script to launch the Tkinter UI

This script demonstrates the main window UI without requiring real cameras.
"""

import tkinter as tk
from src.presentation_layer.main_window import MainWindow


def main():
    """Launch the UI demo."""
    print("=" * 60)
    print("Cam AI - Dual Camera Label Inspection System")
    print("=" * 60)
    print("\nLaunching UI...")
    print("\nUI Features:")
    print("  ✓ Left Panel: Camera Previews (Upper & Lower)")
    print("  ✓ Center Panel: Control Panel (Template selection, Trigger)")
    print("  ✓ Right Panel: Results Display (OK/NG, Scores, Timing)")
    print("\nNote: Camera previews will show placeholders until cameras are connected")
    print("=" * 60)
    
    # Create root window
    root = tk.Tk()
    
    # Create main window
    app = MainWindow(root)
    
    # Start main loop
    root.mainloop()


if __name__ == "__main__":
    main()

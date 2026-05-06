"""
Test OCR with actual template images
"""

import cv2
import logging
from src.application_layer.template_manager import TemplateManager
from src.application_layer.configuration_manager import ConfigurationManager

# Setup logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(levelname)s - %(name)s - %(message)s'
)

def main():
    print("=" * 70)
    print("Testing Template OCR")
    print("=" * 70)
    
    # Load test image
    image_path = "data/images/datatemp.jpg"
    print(f"\n1. Loading image: {image_path}")
    
    try:
        image = cv2.imread(image_path)
        if image is None:
            print(f"ERROR: Could not load image from {image_path}")
            return
        
        print(f"   Image loaded: {image.shape}")
        
        # Initialize managers
        print("\n2. Initializing OCR engine directly...")
        from src.processing_layer.simple_ocr import HybridOCR
        
        ocr_engine = HybridOCR(lang='eng+rus+chi_sim', use_easy_gpu=False)
        print("   OCR engine initialized")
        
        # Extract text
        print("\n3. Extracting text with OCR...")
        print("   (This will use Golden Config preprocessing internally)")
        result = ocr_engine.extract_text(image)
        
        print("\n" + "=" * 70)
        print("RESULTS")
        print("=" * 70)
        print(f"Input Image Size: {image.shape[1]}x{image.shape[0]}")
        print(f"Success: {result.success}")
        print(f"Extracted Text Length: {len(result.full_text)} characters")
        print(f"Processing Time: {result.processing_time:.3f}s")
        print(f"\nExtracted Text:")
        print("-" * 70)
        print(result.full_text if result.full_text else "(No text detected)")
        print("-" * 70)
        
        if result.error_message:
            print(f"\nError Message: {result.error_message}")
        
        if result.full_text:
            print("\n[OK] OCR extraction successful!")
        else:
            print("\n[FAIL] OCR returned empty text")
            print("\nPossible causes:")
            print("  1. Image quality too low")
            print("  2. No text in image")
            print("  3. OCR engine not initialized properly")
            print("  4. Preprocessing failed")
        
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

# Configuration Guide

The Document Understanding System is highly configurable via `config.py`. Below are the primary settings for CA firm administrators.

## 1. Directory Paths
Define where files are uploaded and saved.
```python
BASE_DIR = Path(__file__).parent
INPUT_DIR = BASE_DIR / "input_documents"
OUTPUT_DIR = BASE_DIR / "output"
```

## 2. OCR Engine Settings
Toggle engines and adjust quality vs speed.
```python
OCR_ENGINE = 'hybrid' # 'tesseract', 'easyocr', or 'hybrid'
GPU_ACCELERATION = False # Set to True if NVIDIA GPU with CUDA is available
RESIZE_FACTOR = 1.5 # Increase for better accuracy, decrease for speed
```

## 3. Classification Thresholds
```python
CLASSIFICATION_CONFIDENCE_THRESHOLD = 0.60 # Minimum 60% confidence
```

---

# Troubleshooting Guide

## 1. Tesseract Not Found
- **Symptom**: "TesseractNotFoundError" in logs.
- **Fix**: Run `python check_tesseract.py`. Ensure `tesseract.exe` is in the project root or your system PATH.

## 2. Slow Processing
- **Symptom**: Processing takes > 10s per document.
- **Fix**: Reduce `RESIZE_FACTOR` in `config.py` to `1.0`. Ensure "Denoise" is disabled if documents are already clean.

## 3. EasyOCR Download Stuck
- **Symptom**: System hangs on first document.
- **Fix**: EasyOCR downloads ~100MB of models on first run. Ensure internet access is available for the initial launch.

## 4. UnicodeEncodeError
- **Symptom**: Crash in Windows terminal with emoji display.
- **Fix**: Ensure your terminal supports UTF-8 or use `python run_enhanced.py` which has been patched for Windows compatibility.

import cv2
import numpy as np
import pytesseract
from PIL import Image
from pathlib import Path
import logging
from typing import Dict, Optional, Tuple, List
import re
import threading
import functools
from functools import lru_cache

# Lazy imports for heavy libraries — loaded on first use to avoid startup hang
easyocr = None
torch = None

def _ensure_torch():
    global torch
    if torch is None:
        import torch as _torch
        torch = _torch
    return torch

def _ensure_easyocr():
    global easyocr
    if easyocr is None:
        try:
            import easyocr as _easyocr
            easyocr = _easyocr
        except ImportError:
            pass
    return easyocr

from config import OCR_LANG, OCR_CONFIG, IMAGE_PREPROCESSING, OCR_ENGINE, GPU_ACCELERATION

logger = logging.getLogger(__name__)

# Set Tesseract path - Try multiple locations
def _setup_tesseract():
    """Setup Tesseract with fallback paths"""
    candidates = [
        str(Path(__file__).parent / "tesseract.exe"),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        r"C:\Tesseract-OCR\tesseract.exe",
    ]
    
    from shutil import which
    which_result = which("tesseract")
    if which_result:
        candidates.insert(0, which_result)
    
    for path in candidates:
        if Path(path).exists():
            pytesseract.pytesseract.tesseract_cmd = path
            logger.info(f"Using Tesseract at: {path}")
            return path
    
    logger.error(f"Tesseract not found in any of: {candidates}")
    return None

TESS_PATH = _setup_tesseract()


class OCRExtractor:
    """
    Handles OCR and text extraction with image preprocessing
    Supports Tesseract, EasyOCR and Hybrid modes
    """
    
    _easyocr_reader = None
    _reader_lock = threading.Lock()
    
    def __init__(self, settings: Dict = None):
        self.settings = settings or {}
        
        # Merge config defaults with dynamic settings
        self.preprocessing_config = self.settings.get("image_preprocessing", IMAGE_PREPROCESSING)
        self.ocr_config = self.settings.get("ocr_config", OCR_CONFIG)
        self.ocr_lang = self.settings.get("ocr_lang", OCR_LANG)
        
        # Map human-readable modes to internal engine strings
        # Map human-readable modes to internal engine strings
        ocr_mode_map = {
            "Hybrid (Tesseract + EasyOCR)": "hybrid",
            "High Speed (Tesseract)": "tesseract",
            "Deep Analysis (Cloud Vision)": "easyocr"
        }
        raw_mode = self.settings.get("ocr_mode", "Hybrid (Tesseract + EasyOCR)")
        self.engine = ocr_mode_map.get(raw_mode, raw_mode)
        
        self.use_gpu = self.settings.get("gpu_acceleration", False) and False  # GPU check deferred
        self.high_speed_mode = self.settings.get("high_speed_mode", True)
        self._cache = {}
    
    def _get_easyocr_reader(self):
        """Lazy initialization of EasyOCR reader"""
        if self._easyocr_reader is None:
            with self._reader_lock:
                if self._easyocr_reader is None:
                    _easyocr = _ensure_easyocr()
                    if _easyocr:
                        # Check GPU availability lazily
                        _torch = _ensure_torch()
                        use_gpu = self.use_gpu and (_torch is not None) and _torch.cuda.is_available()
                        logger.info("Initializing EasyOCR reader...")
                        self._easyocr_reader = _easyocr.Reader(['en'], gpu=use_gpu)
        return self._easyocr_reader

    def extract_text(self, image_path: str) -> Dict:
        """
        Extract text from image with preprocessing and selected engine.
        Uses persistent cache across documents in the same worker.
        """
        try:
            logger.info(f"Processing image: {image_path} using {self.engine} engine")
            
            # Check cache first
            cache_key = f"{image_path}_{self.engine}"
            if cache_key in self._cache:
                logger.info(f"Using cached OCR results for {image_path}")
                return self._cache[cache_key]

            image = self._load_image(image_path)
            if image is None:
                return {"text": "", "confidence": 0.0, "error": "Failed to load image"}
            
            # Smart Preprocessing: Skip expensive steps in high speed mode
            # unless we're using hybrid or deep analysis
            is_pdf = image_path.lower().endswith('.pdf')
            skip_denoise = (self.high_speed_mode and self.engine == 'tesseract') or is_pdf
            
            processed_image = self._preprocess_image(image, skip_denoise=skip_denoise)
            
            text = ""
            confidence = 0.0
            engine_used = self.engine

            if self.engine == 'tesseract':
                text, confidence = self._perform_tesseract_ocr(processed_image)
            
            elif self.engine == 'easyocr':
                # For Deep Analysis, we use EasyOCR which often handles noise better
                text, confidence = self._perform_easyocr(image)
            
            elif self.engine == 'hybrid':
                # First try Tesseract on preprocessed image
                text, confidence = self._perform_tesseract_ocr(processed_image)
                
                # If confidence is low, try EasyOCR on raw image
                if confidence < 0.7 or len(text.strip()) < 15:
                    logger.info("Tesseract confidence low, falling back to EasyOCR for better accuracy")
                    e_text, e_conf = self._perform_easyocr(image)
                    
                    if e_conf > confidence:
                        text = e_text
                        confidence = e_conf
                        engine_used = "hybrid (easyocr fallback)"
            
            cleaned_text = self._clean_text(text)
            
            result = {
                "text": cleaned_text,
                "raw_text": text,
                "confidence": confidence,
                "image_path": image_path,
                "engine": engine_used,
                "preprocessing_applied": True
            }
            
            # Cache result
            self._cache[cache_key] = result
            return result
            
        except Exception as e:
            logger.error(f"Error extracting text from {image_path}: {str(e)}")
            return {"text": "", "confidence": 0.0, "error": str(e)}

    def _perform_tesseract_ocr(self, image: np.ndarray) -> Tuple[str, float]:
        """Perform Tesseract OCR"""
        try:
            if not TESS_PATH:
                return "", 0.0
            
            ocr_data = pytesseract.image_to_data(
                image, lang=self.ocr_lang, config=self.ocr_config,
                output_type=pytesseract.Output.DICT
            )
            text = pytesseract.image_to_string(image, lang=self.ocr_lang, config=self.ocr_config)
            
            confidences = [int(c) for c in ocr_data.get('conf', []) if c != '-1' and str(c).strip().isdigit()]
            avg_confidence = np.mean(confidences) / 100.0 if confidences else 0.5
            return text, avg_confidence
        except Exception as e:
            logger.warning(f"Tesseract failed: {e}")
            return "", 0.0

    def _perform_easyocr(self, image: np.ndarray) -> Tuple[str, float]:
        """Perform EasyOCR"""
        try:
            reader = self._get_easyocr_reader()
            if not reader:
                return "", 0.0
            
            # EasyOCR can take image path or numpy array
            results = reader.readtext(image)
            
            text_parts = []
            confidences = []
            
            for (bbox, text, prob) in results:
                text_parts.append(text)
                confidences.append(prob)
            
            full_text = " ".join(text_parts)
            avg_conf = np.mean(confidences) if confidences else 0.0
            return full_text, avg_conf
        except Exception as e:
            logger.warning(f"EasyOCR failed: {e}")
            return "", 0.0

    def _load_image(self, image_path: str) -> Optional[np.ndarray]:
        """Load image from file with robustness"""
        try:
            # Try PIL first as it's often more stable for memory allocation
            pil_image = Image.open(image_path)
            if pil_image.mode != 'RGB':
                pil_image = pil_image.convert('RGB')
            # Convert to OpenCV BGR format
            return cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
        except Exception as e:
            try:
                # Fallback to OpenCV
                image = cv2.imread(image_path)
                if image is not None:
                    return image
            except:
                pass
            logger.error(f"Error loading image {image_path}: {str(e)}")
            return None

    def _preprocess_image(self, image: np.ndarray, skip_denoise: bool = False) -> np.ndarray:
        """Apply preprocessing steps"""
        try:
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image
            
            # Resize (Critical for small text, but slow for huge images)
            if self.preprocessing_config.get("resize_factor", 1.0) != 1.0:
                f = self.preprocessing_config["resize_factor"]
                # Only resize if image is not already very large
                if image.shape[0] * image.shape[1] < 4000000: # 4MP threshold
                    gray = cv2.resize(gray, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
            
            # Denoise - Skip if in high speed mode as it's very slow
            if self.preprocessing_config.get("denoise", False) and not skip_denoise:
                gray = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)

            # Morphological opening to remove small noise speckles
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 1))
            gray = cv2.morphologyEx(gray, cv2.MORPH_OPEN, kernel)
            
            # Deskew - Minor performance hit
            if self.preprocessing_config.get("deskew", False):
                # Only deskew if image is reasonably sized
                if gray.shape[0] * gray.shape[1] < 10000000:
                    gray = self._deskew_image(gray)
            
            # CLAHE - Fast enough
            if self.preprocessing_config.get("clahe", False):
                clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
                gray = clahe.apply(gray)
            
            # Thresholding - Very fast
            if self.preprocessing_config.get("threshold", False):
                gray = cv2.adaptiveThreshold(
                    gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                    cv2.THRESH_BINARY, 11, 2
                )
            
            return gray
        except Exception as e:
            logger.warning(f"Preprocessing error: {e}")
            return image

    def _deskew_image(self, image: np.ndarray) -> np.ndarray:
        """Deskew tilted image"""
        try:
            coords = np.column_stack(np.where(image > 0))
            angle = cv2.minAreaRect(coords)[-1]
            if angle < -45:
                angle = -(90 + angle)
            else:
                angle = -angle
            
            (h, w) = image.shape[:2]
            center = (w // 2, h // 2)
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            return cv2.warpAffine(image, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        except:
            return image

    def _clean_text(self, text: str) -> str:
        """Clean and normalize extracted text for accurate classification."""
        if not text:
            return ""
        # Normalize whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove OCR garbage: keep alphanumerics, currency, common punctuation
        text = re.sub(r'[^\w\s\-.,/:@#₹$%&()\[\]{}|_=+]', '', text)
        # Remove isolated single characters on their own (OCR artifacts)
        text = re.sub(r'(?<![\w])([^\w\s])(?![\w])', '', text)
        # Collapse multiple spaces again
        text = re.sub(r'  +', ' ', text)
        return text.strip()

    def extract_with_layout(self, image_path: str) -> Dict:
        """Extract text with layout information"""
        # This remains Tesseract-centric for now as EasyOCR layout is different
        try:
            image = self._load_image(image_path)
            processed = self._preprocess_image(image)
            ocr_data = pytesseract.image_to_data(processed, lang=self.ocr_lang, config=self.ocr_config, output_type=pytesseract.Output.DICT)
            
            layout = []
            for i in range(len(ocr_data['text'])):
                if int(ocr_data['conf'][i]) > 30:
                    layout.append({
                        'text': ocr_data['text'][i],
                        'left': ocr_data['left'][i],
                        'top': ocr_data['top'][i],
                        'width': ocr_data['width'][i],
                        'height': ocr_data['height'][i],
                        'conf': ocr_data['conf'][i]
                    })
            return {"text": self._clean_text(" ".join(ocr_data['text'])), "layout": layout, "image_path": image_path}
        except Exception as e:
            return {"text": "", "layout": [], "error": str(e)}

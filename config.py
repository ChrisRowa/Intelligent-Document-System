"""
Configuration file for Document Understanding System
Enhanced for maximum classification accuracy
"""
import os
from pathlib import Path

# Base directories
BASE_DIR = Path(__file__).parent
INPUT_DIR = BASE_DIR / "input_documents"
OUTPUT_DIR = BASE_DIR / "output"
LOGS_DIR = BASE_DIR / "logs"

# Create directories if they don't exist
INPUT_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

# Subdirectories for segregated documents
SEGREGATED_DIRS = {
    "Invoice": OUTPUT_DIR / "invoices",
    "Bill": OUTPUT_DIR / "bills",
    "Electricity Bill": OUTPUT_DIR / "bills" / "electricity",
    "Water Bill": OUTPUT_DIR / "bills" / "water",
    "Gas Bill": OUTPUT_DIR / "bills" / "gas",
    "Phone/Mobile Bill": OUTPUT_DIR / "bills" / "phone",
    "Internet Bill": OUTPUT_DIR / "bills" / "internet",
    "Credit Card Bill": OUTPUT_DIR / "bills" / "credit_card",
    "Insurance Bill": OUTPUT_DIR / "bills" / "insurance",
    "Rent/Lease Bill": OUTPUT_DIR / "bills" / "rent",
    "Subscription Bill": OUTPUT_DIR / "bills" / "subscription",
    "Utility Bill": OUTPUT_DIR / "bills" / "utility",
    "PAN Card": OUTPUT_DIR / "pan_cards",
    "GST Document": OUTPUT_DIR / "gst_documents",
    "Unknown": OUTPUT_DIR / "unknown"
}

# Create segregated directories
for dir_path in SEGREGATED_DIRS.values():
    dir_path.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# OCR Configuration
# ---------------------------------------------------------------------------
def _resolve_tesseract_path() -> str:
    """Resolve Tesseract executable path from env, PATH, or common locations."""
    env_path = os.environ.get("TESSERACT_CMD")
    if env_path and Path(env_path).exists():
        return env_path

    from shutil import which
    which_path = which("tesseract")
    if which_path:
        return which_path

    common_paths = [
        str(BASE_DIR / "tesseract.exe"),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        r"C:\Tesseract-OCR\tesseract.exe",
    ]
    for path in common_paths:
        if Path(path).exists():
            return path

    return common_paths[0]  # Best guess fallback


TESSERACT_PATH = _resolve_tesseract_path()

# OEM 3 = LSTM engine, PSM 6 = Assume uniform block of text
# PSM 4 is better for multi-column layouts; try both if needed
OCR_LANG = "eng"
OCR_CONFIG = r'--oem 3 --psm 6'

# ---------------------------------------------------------------------------
# Performance / ML settings
# ---------------------------------------------------------------------------
GPU_ACCELERATION = False
BATCH_PROCESSING = True
PARALLEL_WORKERS = 4
ENABLE_ANALYTICS = True
ENABLE_REAL_TIME = True
WEB_SOCKETS = True
DASHBOARD_ENABLED = True

# OCR Engine: 'tesseract' | 'easyocr' | 'hybrid'
OCR_ENGINE = 'hybrid'

# Enhanced image preprocessing
IMAGE_PREPROCESSING = {
    "resize_factor": 1.5,
    "denoise": True,
    "threshold": True,
    "deskew": True,
    "grayscale": True,
    "clahe": True
}

# ---------------------------------------------------------------------------
# Classification keyword lists (used by legacy classifier.py; the primary
# classifier_ml.py uses its own WEIGHTED_KEYWORDS registry).
# ---------------------------------------------------------------------------
DOCUMENT_KEYWORDS = {
    "Invoice": [
        "invoice", "invoice no", "invoice number", "invoice date",
        "tax invoice", "commercial invoice", "proforma invoice",
        "bill to", "ship to", "invoice #", "sales invoice",
        "purchase order", "po number", "payment terms", "bank details",
        "ifsc code", "taxable value", "total tax", "total due",
        "seller address", "buyer address",
    ],
    "Bill": [
        "bill", "billing", "amount due", "bill number", "bill date",
        "utility bill", "electricity bill", "water bill", "phone bill",
        "mobile bill", "internet bill", "gas bill", "power bill",
        "telecom bill", "broadband bill", "municipal bill", "cable bill",
        "satellite bill", "streaming bill", "subscription bill", "rent bill",
        "maintenance bill", "society bill", "property tax bill", "insurance bill",
        "credit card bill", "loan bill", "emi bill", "due amount", "total due",
        "payable amount", "outstanding amount", "current charges", "previous dues",
        "meter reading", "units consumed", "kwh", "billing period",
        "consumer no", "customer id", "account number", "service provider",
        "fixed charges", "energy charges", "statement of account",
    ],
    "PAN Card": [
        "income tax department", "permanent account number", "pan",
        "govt. of india", "govt of india", "signature", "father", "date of birth",
        "p.a.n", "income tax dept", "individual pan", "taxpayer",
        "permanent account number card", "pan card", "aadhar",
    ],
    "GST Document": [
        "gstin", "gst", "goods and services tax", "igst", "cgst", "sgst",
        "tax invoice", "hsn", "sac code", "gstin no", "place of supply",
        "gst invoice", "gst bill", "gst number", "gst no", "gstr",
        "taxable value", "rate of tax", "gst rate", "input tax credit",
        "reverse charge", "e-way bill", "eway bill", "central tax",
        "state tax", "integrated tax", "form gstr", "filing date",
        "acknowledgment number", "return period",
    ],
}

# ---------------------------------------------------------------------------
# Validation rules (patterns match OCR uppercase output)
# ---------------------------------------------------------------------------
VALIDATION_RULES = {
    "PAN": {
        "pattern": r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$",
        "length": 10
    },
    "GSTIN": {
        "pattern": r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$",
        "length": 15
    },
    "date_formats": [
        "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d",
        "%d.%m.%Y", "%d %b %Y", "%d %B %Y",
        "%b %d, %Y", "%B %d, %Y",
        "%d/%m/%y", "%d-%m-%y",
    ],
    "amount_pattern": r"(?:Rs\.?\s*|INR\s*|₹\s*)?(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)"
}

# ---------------------------------------------------------------------------
# CSV output column definitions
# ---------------------------------------------------------------------------
CSV_COLUMNS = {
    "Invoice": [
        "file_name", "document_type", "invoice_number", "invoice_date",
        "vendor_name", "customer_name", "total_amount", "tax_amount",
        "net_amount", "currency", "due_date", "extraction_confidence",
        "validation_status", "errors"
    ],
    "Bill": [
        "file_name", "document_type", "bill_number", "bill_date",
        "biller_name", "customer_name", "total_amount", "due_date",
        "bill_type", "extraction_confidence", "validation_status", "errors"
    ],
    "PAN Card": [
        "file_name", "document_type", "pan_number", "name", "father_name",
        "date_of_birth", "extraction_confidence", "validation_status", "errors"
    ],
    "GST Document": [
        "file_name", "document_type", "gstin", "invoice_number", "invoice_date",
        "vendor_name", "customer_gstin", "taxable_amount", "cgst", "sgst",
        "igst", "total_amount", "extraction_confidence", "validation_status", "errors"
    ],
    "Unknown": [
        "file_name", "document_type", "extracted_text_preview",
        "classification_confidence", "reason"
    ]
}

# ---------------------------------------------------------------------------
# Confidence thresholds
# Lower classification threshold → fewer documents land in "Unknown"
# ---------------------------------------------------------------------------
CLASSIFICATION_CONFIDENCE_THRESHOLD = 0.35   # 35% — permissive enough for partial OCR
EXTRACTION_CONFIDENCE_THRESHOLD = 0.40        # 40% for field extraction

# ---------------------------------------------------------------------------
# Bill type keyword patterns for sub-type detection
# ---------------------------------------------------------------------------
BILL_TYPE_PATTERNS = {
    "Electricity Bill": [
        "electricity", "power", "energy", "kwh", "units consumed", "meter reading",
        "discom", "bescom", "mseb", "tneb", "kseb", "mpedcl", "uppcl", "jbvnl",
        "energy charges", "fixed charges", "demand charges", "eb bill",
        "electric bill", "power bill", "watt", "load", "sanctioned load",
    ],
    "Water Bill": [
        "water", "municipal", "corporation", "jal board", "water supply",
        "mcd", "dmrc", "bwssb", "kmc", "bmc", "ghmc", "water charges",
        "water tax", "water connection", "water meter", "potable water",
    ],
    "Gas Bill": [
        "gas", "lpg", "piped gas", "cng", "png", "indane", "bharat gas",
        "hp gas", "igl", "mahanagar gas", "adani gas", "gas connection",
        "gas charges", "calorific value", "gas consumption",
    ],
    "Phone/Mobile Bill": [
        "phone", "mobile", "cellular", "prepaid", "postpaid", "airtel",
        "jio", "vi", "bsnl", "idea", "vodafone", "reliance", "aircel",
        "call charges", "sms charges", "roaming", "data usage", "mobile number",
        "subscriber", "plan charges", "talktime",
    ],
    "Internet Bill": [
        "internet", "broadband", "wifi", "fiber", "data connection",
        "jiofiber", "act fibernet", "airtel xstream", "bsnl broadband", "tikona",
        "data usage", "bandwidth", "speed", "mbps", "gbps",
    ],
    "Credit Card Bill": [
        "credit card", "card statement", "card bill", "minimum due",
        "total outstanding", "credit limit", "available credit", "hdfc card",
        "icici card", "sbi card", "axis card", "citibank", "standard chartered",
        "reward points", "cashback", "card number", "statement date",
        "payment due date", "closing balance",
    ],
    "Insurance Bill": [
        "insurance", "premium", "policy", "lic", "icici prudential",
        "hdfc life", "sbi life", "max life", "tata aig", "bajaj allianz",
        "policy number", "insured name", "sum assured", "maturity date",
        "renewal premium", "life insurance", "health insurance",
    ],
    "Rent/Lease Bill": [
        "rent", "lease", "maintenance", "society", "apartment", "flat",
        "office rent", "commercial rent", "residential rent", "society charges",
        "maintenance charges", "housing", "tenant", "landlord",
        "property", "security deposit",
    ],
    "Subscription Bill": [
        "subscription", "netflix", "amazon prime", "disney+ hotstar", "spotify",
        "youtube premium", "apple music", "prime video", "ott subscription",
        "monthly subscription", "annual subscription", "renewal",
        "hotstar", "zee5", "sonyliv",
    ],
}

# ---------------------------------------------------------------------------
# Web Server Settings
# ---------------------------------------------------------------------------
WEB_HOST = '0.0.0.0'
WEB_PORT = 5000
SECRET_KEY = 'ipcv-enhanced-2024'

# Logging configuration
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_LEVEL = "INFO"

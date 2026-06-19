"""
IPCV System - End-to-End Validation & Accuracy Check
Runs import checks, classifier unit tests, and flow verification.
"""
import sys
import os
import re
import importlib
import traceback
from pathlib import Path

# Force UTF-8 output on Windows to avoid cp1252 encoding errors
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE))

PASS = "[PASS]"
FAIL = "[FAIL]"
WARN = "[WARN]"
INFO = "[INFO]"

results = {"passed": 0, "failed": 0, "warnings": 0}


def ok(msg):
    results["passed"] += 1
    print(f"  {PASS} {msg}")


def fail(msg, error=""):
    results["failed"] += 1
    print(f"  {FAIL} {msg}")
    if error:
        print(f"         -> {error}")


def warn(msg):
    results["warnings"] += 1
    print(f"  {WARN} {msg}")


def section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print('='*60)


# ============================================================
# 1. Import checks
# ============================================================
section("1. MODULE IMPORT CHECKS")

modules_to_check = [
    ("config", "config"),
    ("classifier_ml", "classifier_ml"),
    ("classifier", "classifier"),
    ("ocr_extractor", "ocr_extractor"),
    ("validator", "validator"),
    ("csv_generator", "csv_generator"),
    ("settings_manager", "settings_manager"),
    ("extractors.base_extractor", "extractors.base_extractor"),
    ("extractors.invoice_extractor", "extractors.invoice_extractor"),
    ("extractors.bill_extractor", "extractors.bill_extractor"),
    ("extractors.pan_extractor", "extractors.pan_extractor"),
    ("extractors.gst_extractor", "extractors.gst_extractor"),
    ("extractors.receipt_extractor", "extractors.receipt_extractor"),
]

for label, mod_name in modules_to_check:
    try:
        mod = importlib.import_module(mod_name)
        ok(f"{label} imported")
    except Exception as e:
        fail(f"{label} import failed", str(e))


# ============================================================
# 2. Config sanity
# ============================================================
section("2. CONFIG SANITY CHECKS")

try:
    import config as cfg

    if hasattr(cfg, 'CLASSIFICATION_CONFIDENCE_THRESHOLD'):
        t = cfg.CLASSIFICATION_CONFIDENCE_THRESHOLD
        if 0 < t <= 0.5:
            ok(f"Confidence threshold = {t:.2f} (permissive, good for OCR)")
        elif t > 0.5:
            warn(f"Confidence threshold = {t:.2f} — may over-reject documents")
        else:
            fail("Confidence threshold is 0 or negative")
    else:
        fail("CLASSIFICATION_CONFIDENCE_THRESHOLD missing from config")

    for doc_type in ["Invoice", "Bill", "GST Document", "PAN Card"]:
        kws = cfg.DOCUMENT_KEYWORDS.get(doc_type, [])
        if len(kws) >= 5:
            ok(f"DOCUMENT_KEYWORDS['{doc_type}'] has {len(kws)} keywords")
        else:
            warn(f"DOCUMENT_KEYWORDS['{doc_type}'] only has {len(kws)} keywords")

    # Check BILL_TYPE_PATTERNS
    for bt in ["Electricity Bill", "Water Bill", "Gas Bill", "Phone/Mobile Bill",
               "Internet Bill", "Credit Card Bill"]:
        pats = cfg.BILL_TYPE_PATTERNS.get(bt, [])
        if len(pats) >= 5:
            ok(f"BILL_TYPE_PATTERNS['{bt}'] has {len(pats)} patterns")
        else:
            warn(f"BILL_TYPE_PATTERNS['{bt}'] only has {len(pats)} patterns")

    # Check output dirs exist
    for name, path in cfg.SEGREGATED_DIRS.items():
        if Path(path).exists():
            ok(f"Output dir exists: {name}")
        else:
            fail(f"Output dir missing: {name} ({path})")

except Exception as e:
    fail("Config check failed", traceback.format_exc(limit=2))


# ============================================================
# 3. Classifier accuracy tests
# ============================================================
section("3. CLASSIFIER ACCURACY TESTS (Rule-Based)")

TEST_CASES = [
    # (sample_text, expected_type)
    # --- GST Documents ---
    (
        "TAX INVOICE GSTIN 27AAPFU0939F1ZV Goods and Services Tax "
        "CGST @ 9% SGST @ 9% Place of Supply Maharashtra HSN 8471 "
        "Taxable Value 10000 Total Amount 11800",
        "GST Document"
    ),
    (
        "GST Invoice No: GST/2024/001 GSTIN: 07AAECM4890P1ZY "
        "IGST 18% Input Tax Credit E-way Bill 12345678 "
        "Total Payable 59000 INR",
        "GST Document"
    ),
    # --- PAN Cards ---
    (
        "Income Tax Department Govt of India Permanent Account Number "
        "ABCDE1234F Date of Birth 01/01/1990 Father Name RAMESH KUMAR "
        "Signature",
        "PAN Card"
    ),
    (
        "INCOME TAX DEPT PERMANENT ACCOUNT NUMBER CARD "
        "Name PRIYA SHARMA P.A.N FGHIJ5678K Father's Name VIJAY SHARMA",
        "PAN Card"
    ),
    # --- Invoices ---
    (
        "Tax Invoice Invoice No: INV-2024-001 Invoice Date: 15/03/2024 "
        "Bill To: ABC Corp Ship To: XYZ Ltd "
        "IFSC Code HDFC0001234 Bank Details Payment Terms 30 days "
        "Total Amount 25000 INR",
        "Invoice"
    ),
    (
        "Commercial Invoice Purchase Order PO-2024-100 "
        "Seller Address Buyer Address Taxable Value 50000 "
        "Total Tax 9000 Invoice Summary",
        "Invoice"
    ),
    # --- Bills ---
    (
        "Electricity Bill Consumer No: 1234567 Meter Reading: 1500 units "
        "Units Consumed: 300 kWh Energy Charges Fixed Charges "
        "Billing Period Jan 2024 Amount Due 2500 Due Date 25/01/2024",
        "Bill"
    ),
    (
        "Airtel Mobile Bill Postpaid Statement of Account "
        "Customer ID: 9876543210 Call Charges Data Usage Roaming "
        "Total Bill Amount 850 Due Date 15/02/2024",
        "Bill"
    ),
    (
        "BESCOM Electricity Bill Account Number 12345 "
        "Previous Balance Current Charges Outstanding Amount 3200 "
        "Pay By: 10/03/2024",
        "Bill"
    ),
    # --- Unknown ---
    (
        "Random text that does not match any document type",
        "Unknown"
    ),
    (
        "Photo of a landscape",
        "Unknown"
    ),
]

try:
    from classifier_ml import HybridDocumentClassifier

    clf = HybridDocumentClassifier(use_ml=False)
    correct = 0
    total = len(TEST_CASES)

    for i, (text, expected) in enumerate(TEST_CASES, 1):
        try:
            doc_type, conf, details = clf.classify(text)
            if doc_type == expected:
                correct += 1
                ok(f"Test {i:02d}: '{expected}' OK  (conf={conf:.2f})")
            else:
                fail(
                    f"Test {i:02d}: Expected '{expected}', got '{doc_type}' (conf={conf:.2f})",
                    f"Keywords matched: {details.get('matched_keywords', [])[:5]}"
                )
        except Exception as e:
            fail(f"Test {i:02d}: Exception during classify", str(e))

    accuracy = correct / total * 100
    print(f"\n  Rule-Based Accuracy: {correct}/{total} = {accuracy:.1f}%")
    if accuracy >= 90:
        ok(f"Classification accuracy EXCELLENT ({accuracy:.1f}%)")
    elif accuracy >= 75:
        warn(f"Classification accuracy ACCEPTABLE ({accuracy:.1f}%) — room for improvement")
    else:
        fail(f"Classification accuracy LOW ({accuracy:.1f}%) — needs improvement")

except Exception as e:
    fail("Classifier accuracy test failed", traceback.format_exc(limit=3))


# ============================================================
# 4. Extractor field tests
# ============================================================
section("4. FIELD EXTRACTION TESTS")

try:
    from extractors.gst_extractor import GSTExtractor
    gst_ext = GSTExtractor()
    gst_text = (
        "TAX INVOICE\nGSTIN: 27AAPFU0939F1ZV\nInvoice No: GST/24/001\n"
        "Invoice Date: 15/03/2024\nPlace of Supply: Maharashtra\n"
        "CGST: 900.00\nSGST: 900.00\nTotal: 10800.00"
    )
    gst_data = gst_ext.extract(gst_text)
    if gst_data.get("gstin"):
        ok(f"GSTExtractor: GSTIN = {gst_data['gstin']}")
    else:
        warn("GSTExtractor: GSTIN not extracted")

    if gst_data.get("cgst", 0) > 0:
        ok(f"GSTExtractor: CGST = {gst_data['cgst']}")
    else:
        warn("GSTExtractor: CGST not extracted")

    if gst_data.get("total_amount", 0) > 0:
        ok(f"GSTExtractor: Total = {gst_data['total_amount']}")
    else:
        warn("GSTExtractor: Total amount not extracted")

except Exception as e:
    fail("GSTExtractor test failed", traceback.format_exc(limit=2))

try:
    from extractors.pan_extractor import PANExtractor
    pan_ext = PANExtractor()
    pan_text = (
        "Income Tax Department Govt of India\n"
        "Permanent Account Number\nABCDE1234F\n"
        "Name: RAJESH KUMAR\nFather's Name: SURESH KUMAR\n"
        "Date of Birth: 01/01/1985"
    )
    pan_data = pan_ext.extract(pan_text)
    if pan_data.get("pan_number"):
        ok(f"PANExtractor: PAN = {pan_data['pan_number']}")
    else:
        warn("PANExtractor: PAN number not extracted")

    if pan_data.get("date_of_birth"):
        ok(f"PANExtractor: DOB = {pan_data['date_of_birth']}")
    else:
        warn("PANExtractor: DOB not extracted")

except Exception as e:
    fail("PANExtractor test failed", traceback.format_exc(limit=2))

try:
    from extractors.invoice_extractor import InvoiceExtractor
    inv_ext = InvoiceExtractor()
    inv_text = (
        "ABC Traders\nTax Invoice\nInvoice No: INV-2024-100\n"
        "Invoice Date: 20/03/2024\nBill To: XYZ Corp\n"
        "Total: 15,750.00\nGST: 2,750.00\nNet Amount: 13,000.00"
    )
    inv_data = inv_ext.extract(inv_text)
    if inv_data.get("invoice_number"):
        ok(f"InvoiceExtractor: Invoice# = {inv_data['invoice_number']}")
    else:
        warn("InvoiceExtractor: invoice_number not extracted")

    if inv_data.get("total_amount", 0) > 0:
        ok(f"InvoiceExtractor: Total = {inv_data['total_amount']}")
    else:
        warn("InvoiceExtractor: total_amount not extracted")

except Exception as e:
    fail("InvoiceExtractor test failed", traceback.format_exc(limit=2))

try:
    from extractors.bill_extractor import BillExtractor
    bill_ext = BillExtractor()
    bill_text = (
        "BESCOM - Electricity Bill\nConsumer No: 9876543\n"
        "Bill Date: 01/03/2024\nMeter Reading: 3500 units\n"
        "Units Consumed: 300 kWh\nEnergy Charges: 2100.00\n"
        "Fixed Charges: 200.00\nAmount Due: 2300.00\nDue Date: 15/03/2024"
    )
    bill_data = bill_ext.extract(bill_text)
    if bill_data.get("bill_type"):
        ok(f"BillExtractor: Type = {bill_data['bill_type']}")
    else:
        warn("BillExtractor: bill_type not detected")

    if bill_data.get("total_amount", 0) > 0:
        ok(f"BillExtractor: Amount = {bill_data['total_amount']}")
    else:
        warn("BillExtractor: total_amount not extracted")

    if bill_data.get("customer_id"):
        ok(f"BillExtractor: Customer ID = {bill_data['customer_id']}")
    else:
        warn("BillExtractor: customer_id not extracted")

except Exception as e:
    fail("BillExtractor test failed", traceback.format_exc(limit=2))


# ============================================================
# 5. Validator tests
# ============================================================
section("5. VALIDATOR TESTS")

try:
    from validator import DataValidator
    val = DataValidator()

    # PAN validation
    is_valid, errs = val.validate("PAN Card", {"pan_number": "ABCDE1234F"})
    if is_valid:
        ok("Validator: Valid PAN accepted")
    else:
        fail("Validator: Valid PAN rejected", str(errs))

    is_valid, errs = val.validate("PAN Card", {"pan_number": "INVALID123"})
    if not is_valid:
        ok("Validator: Invalid PAN rejected correctly")
    else:
        fail("Validator: Invalid PAN was not rejected!")

    # GSTIN validation
    is_valid, errs = val.validate("GST Document", {"gstin": "27AAPFU0939F1ZV", "total_amount": 5000})
    if is_valid:
        ok("Validator: Valid GSTIN accepted")
    else:
        warn(f"Validator: Valid GSTIN had errors: {errs}")

    # GST conflict check
    is_valid, errs = val.validate("GST Document", {"gstin": "27AAPFU0939F1ZV", "total_amount": 1000, "cgst": 100, "sgst": 100, "igst": 50})
    if not is_valid and any("Cannot have both" in e for e in errs):
        ok("Validator: CGST+SGST+IGST conflict detected")
    else:
        fail("Validator: Should have caught CGST+IGST conflict", str(errs))

    # Negative amount check
    is_valid, errs = val.validate("Invoice", {"total_amount": -100})
    if not is_valid:
        ok("Validator: Negative invoice amount rejected")
    else:
        fail("Validator: Negative amount was not caught!")

except Exception as e:
    fail("Validator tests failed", traceback.format_exc(limit=2))


# ============================================================
# 6. File structure check
# ============================================================
section("6. FILE STRUCTURE CHECK")

critical_files = [
    "main.py", "enhanced_app.py", "classifier_ml.py", "classifier.py",
    "config.py", "ocr_extractor.py", "validator.py", "csv_generator.py",
    "settings_manager.py", "dashboard.py",
    "extractors/__init__.py", "extractors/base_extractor.py",
    "extractors/invoice_extractor.py", "extractors/bill_extractor.py",
    "extractors/pan_extractor.py", "extractors/gst_extractor.py",
    "extractors/receipt_extractor.py",
    "templates/index.html", "templates/login.html",
]

for fname in critical_files:
    fpath = BASE / fname
    if fpath.exists():
        size = fpath.stat().st_size
        if size > 0:
            ok(f"{fname} ({size} bytes)")
        else:
            warn(f"{fname} exists but is empty!")
    else:
        fail(f"Missing: {fname}")


# ============================================================
# 7. Tesseract availability
# ============================================================
section("7. TESSERACT OCR CHECK")

try:
    import pytesseract
    from config import TESSERACT_PATH
    tess_path = Path(TESSERACT_PATH)
    if tess_path.exists():
        ok(f"Tesseract found at: {TESSERACT_PATH}")
        try:
            ver = pytesseract.get_tesseract_version()
            ok(f"Tesseract version: {ver}")
        except Exception as e:
            warn(f"Tesseract binary found but version check failed: {e}")
    else:
        warn(f"Tesseract not found at: {TESSERACT_PATH} (OCR may fail)")
except Exception as e:
    warn(f"Tesseract check failed: {e}")


# ============================================================
# SUMMARY
# ============================================================
print(f"\n{'='*60}")
print(f"  FINAL SUMMARY")
print('='*60)
total_checks = results["passed"] + results["failed"] + results["warnings"]
print(f"  Total Checks : {total_checks}")
print(f"  Passed    : {results['passed']}")
print(f"  Failed    : {results['failed']}")
print(f"  Warnings  : {results['warnings']}")
print()

if results["failed"] == 0:
    print("  ALL CHECKS PASSED -- System is ready for production!")
elif results["failed"] <= 3:
    print("  WARNING: Minor issues detected -- review failures above before deploying.")
else:
    print("  ERROR: Critical issues found -- do NOT deploy until failures are fixed.")

print('='*60)
sys.exit(0 if results["failed"] == 0 else 1)

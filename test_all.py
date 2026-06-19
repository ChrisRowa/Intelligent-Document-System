import sys
sys.path.insert(0, '.')

print('=== FULL EXTRACTOR TEST ===')

from extractors.invoice_extractor import InvoiceExtractor
from extractors.bill_extractor import BillExtractor
from extractors.gst_extractor import GSTExtractor
from extractors.pan_extractor import PANExtractor
from extractors.receipt_extractor import ReceiptExtractor

tests = [
    ('Invoice', InvoiceExtractor(), 'Tax Invoice No: INV-001 Date: 01/04/2025 Bill To: ABC Corp Grand Total: 11800'),
    ('GST Document', GSTExtractor(), 'GSTIN: 27ABCDE1234F1Z5 Tax Invoice Date: 01/03/2025 CGST:900 SGST:900 Total:11800 Place of Supply: MH'),
    ('Electricity Bill', BillExtractor(), 'BESCOM Electricity Bill No: EL-123 Bill Date: 01/04/2025 Total Amount: 1500 Units:300'),
    ('PAN Card', PANExtractor(), 'INCOME TAX DEPARTMENT ABCDE1234F Date of Birth 01/01/1990 RAHUL KUMAR'),
    ('Receipt', ReceiptExtractor(), 'Receipt No: RC-456 Date: 01/04/2025 Received From: John Amount: 5000'),
]

all_ok = True
for doc_type, extractor, text in tests:
    try:
        result = extractor.extract(text)
        conf = result.get('extraction_confidence', 0)
        keys = [k for k in result if not k.endswith('confidence')]
        print(f"  OK  {doc_type}: conf={conf:.2f}, keys={keys}")
    except AttributeError as e:
        print(f"  FAIL {doc_type}: AttributeError - {e}")
        all_ok = False
    except Exception as e:
        print(f"  FAIL {doc_type}: {type(e).__name__} - {e}")
        all_ok = False

print()
print('=== CLASSIFIER TEST ===')
from classifier_ml import HybridDocumentClassifier
hc = HybridDocumentClassifier(use_ml=False)
classify_tests = [
    'Invoice No INV-001 Bill To ABC Grand Total: 11800 INR',
    'GSTIN: 27ABCDE1234F1Z5 Tax Invoice CGST SGST HSN Place of Supply',
    'BESCOM Electricity Bill Bill No EL-123 Units Consumed 300 KWH Meter Reading',
    'INCOME TAX DEPARTMENT PAN ABCDE1234F Date of Birth',
    'Receipt No RC-456 Received From John Amount Paid',
]
for txt in classify_tests:
    t, c, _ = hc.classify(txt)
    print(f"  {t} ({c:.2f}) <- {txt[:55]}")

print()
print('=== VALIDATOR TEST ===')
from validator import DataValidator
v = DataValidator()
for doc_type, extractor, text in tests:
    data = extractor.extract(text)
    ok, errs = v.validate(doc_type, data)
    status = 'Valid' if ok else ('Invalid: ' + str(errs))
    print(f"  {doc_type}: {status}")

print()
print('ALL DONE' if all_ok else 'SOME FAILURES REMAIN')

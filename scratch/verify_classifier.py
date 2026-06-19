from classifier_ml import HybridDocumentClassifier
from classifier import DocumentClassifier

def test_classifiers():
    print("Testing ML Fallback Classifier:")
    clf = HybridDocumentClassifier(use_ml=False)
    
    text1 = "Tax Invoice NO: 99882 \n Bill To: John Doe \n Total: $500 \n GSTIN: 22AAAAA0000A1Z5"
    clf_type, conf, det = clf.classify(text1)
    print(f"Text 1 -> Type: {clf_type}, Confidence: {conf:.2f}") # Expected: Invoice
    
    text2 = "Electricity Bill \n Meter Reading: 40592 \n Amount Due: $120 \n Bill Date: 01/01/2026"
    clf_type, conf, det = clf.classify(text2)
    print(f"Text 2 -> Type: {clf_type}, Confidence: {conf:.2f}") # Expected: Bill
    
    text3 = "Commercial Invoice \n Billing Address: 123 Main St \n Amount Due: $1000 \n invoice date: today"
    clf_type, conf, det = clf.classify(text3)
    print(f"Text 3 -> Type: {clf_type}, Confidence: {conf:.2f}") # Expected: Invoice
    
    text4 = "XYZ Telecom \n Internet Broadband \n Bill To: Jane Doe \n Amount Due: $50"
    clf_type, conf, det = clf.classify(text4)
    print(f"Text 4 -> Type: {clf_type}, Confidence: {conf:.2f}") # Expected: Bill

    print("\nTesting Rule Classifier:")
    clf2 = DocumentClassifier()
    clf_type, conf, det = clf2.classify(text1)
    print(f"Text 1 -> Type: {clf_type}, Confidence: {conf:.2f}") # Expected: Invoice
    
    clf_type, conf, det = clf2.classify(text2)
    print(f"Text 2 -> Type: {clf_type}, Confidence: {conf:.2f}") # Expected: Bill
    
    clf_type, conf, det = clf2.classify(text3)
    print(f"Text 3 -> Type: {clf_type}, Confidence: {conf:.2f}") # Expected: Invoice
    
    clf_type, conf, det = clf2.classify(text4)
    print(f"Text 4 -> Type: {clf_type}, Confidence: {conf:.2f}") # Expected: Bill

if __name__ == '__main__':
    test_classifiers()

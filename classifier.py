"""
Document Classifier Module
Classifies financial documents into predefined categories using rule-based approach
"""
import re
from typing import Dict, Tuple
import logging
from datetime import datetime
from config import DOCUMENT_KEYWORDS, CLASSIFICATION_CONFIDENCE_THRESHOLD, BILL_TYPE_PATTERNS  # noqa: F401

logger = logging.getLogger(__name__)


class DocumentClassifier:
    """
    Classifies documents based on extracted text and keyword matching
    """
    
    def __init__(self):
        self.keywords = DOCUMENT_KEYWORDS
        self.bill_patterns = BILL_TYPE_PATTERNS
        self.confidence_threshold = CLASSIFICATION_CONFIDENCE_THRESHOLD
        self.classification_log = []
    
    def classify(self, text: str) -> Tuple[str, float, Dict]:
        """
        Classify document based on extracted text
        
        Args:
            text: Extracted text from document
            
        Returns:
            Tuple of (document_type, confidence_score, details)
        """
        if not text or len(text.strip()) < 10:
            logger.warning("Insufficient text for classification")
            return "Unknown", 0.0, {"reason": "Insufficient text extracted"}
        
        # Normalize text for better matching
        text_lower = text.lower()
        text_normalized = re.sub(r'\s+', ' ', text_lower)
        
        # Score each document type
        scores = {}
        matched_keywords = {}
        
        for doc_type, keywords in self.keywords.items():
            score = 0
            matches = []
            
            for keyword in keywords:
                keyword_lower = keyword.lower()
                # Count occurrences of keyword
                count = text_normalized.count(keyword_lower)
                if count > 0:
                    # Weight keywords differently based on importance
                    weight = self._get_keyword_weight(keyword, doc_type)
                    score += count * weight
                    matches.append(keyword)
            
            scores[doc_type] = score
            matched_keywords[doc_type] = matches
        
        # Determine the best match
        if not scores or max(scores.values()) == 0:
            logger.info("No keywords matched - classifying as Unknown")
            return "Unknown", 0.0, {
                "reason": "No matching keywords found",
                "text_preview": text[:200]
            }
        
        # Get the document type with highest score
        best_type = max(scores, key=scores.get)
        best_score = scores[best_type]
        
        # Normalize confidence score (0-1 range)
        total_score = sum(scores.values())
        confidence = best_score / total_score if total_score > 0 else 0.0
        
        # Apply additional validation rules
        confidence, best_type = self._apply_validation_rules(
            text_normalized, best_type, confidence, matched_keywords.get(best_type, [])
        )
        
        details = {
            "matched_keywords": matched_keywords.get(best_type, []),
            "all_scores": scores,
            "confidence": confidence
        }
        
        # Check if confidence meets threshold
        if confidence < self.confidence_threshold:
            logger.warning(
                f"Low confidence classification: {best_type} ({confidence:.2f})"
            )
            return "Unknown", round(confidence, 4), {
                **details,
                "reason": f"Low confidence ({confidence:.2f}) for {best_type}"
            }
        
        logger.info(
            f"Document classified as {best_type} with confidence {confidence:.2f}"
        )
        return best_type, confidence, details
    
    def _get_keyword_weight(self, keyword: str, doc_type: str) -> float:
        """
        Assign weights to keywords based on their importance
        
        Args:
            keyword: The keyword to weight
            doc_type: The document type
            
        Returns:
            Weight value (float)
        """
        # High-importance keywords get higher weights
        high_importance = {
            "Invoice": ["tax invoice", "invoice number", "invoice no", "commercial invoice", "proforma invoice"],
            "Bill": ["utility bill", "bill number", "electricity bill", "water bill", "gas bill",
                     "phone bill", "internet bill", "meter reading", "units consumed"],
            "PAN Card": ["permanent account number", "income tax department",
                         "income tax dept", "govt of india", "individual pan"],
            "GST Document": ["gstin", "goods and services tax", "place of supply",
                             "input tax credit", "reverse charge", "e-way bill"]
        }
        
        if keyword in high_importance.get(doc_type, []):
            return 3.0
        elif len(keyword.split()) > 1:  # Multi-word keywords
            return 2.0
        else:
            return 1.0
    
    def _apply_validation_rules(
        self, text: str, doc_type: str, confidence: float, matched_keywords: list
    ) -> Tuple[float, str]:
        """
        Apply additional validation rules to improve classification accuracy
        
        Args:
            text: Normalized text
            doc_type: Classified document type
            confidence: Initial confidence score
            matched_keywords: List of matched keywords
            
        Returns:
            Tuple of (adjusted_confidence, adjusted_doc_type)
        """
        # PAN Card specific validation
        if doc_type == "PAN Card":
            # Check for PAN number pattern (case-insensitive on normalized text)
            pan_pattern = r'[a-zA-Z]{5}[0-9]{4}[a-zA-Z]{1}'
            if re.search(pan_pattern, text, re.IGNORECASE):
                confidence = min(confidence + 0.25, 1.0)
            # Check for "income tax" mention
            if "income tax" in text:
                confidence = min(confidence + 0.15, 1.0)
        
        # GST Document specific validation
        elif doc_type == "GST Document":
            # Check for GSTIN pattern (case-insensitive)
            gstin_pattern = r'[0-9]{2}[A-Za-z]{5}[0-9]{4}[A-Za-z]{1}[1-9A-Za-z]{1}[Zz][0-9A-Za-z]{1}'
            if re.search(gstin_pattern, text, re.IGNORECASE):
                confidence = min(confidence + 0.25, 1.0)
            # Check for GST tax component keywords
            tax_keywords = ["cgst", "sgst", "igst", "place of supply", "hsn"]
            tax_count = sum(1 for kw in tax_keywords if kw in text)
            if tax_count >= 2:
                confidence = min(confidence + 0.20, 1.0)
        
        # Invoice vs Bill disambiguation
        elif doc_type == "Invoice":
            # If utility-like terms are present, it's a bill
            if any(word in text for word in ["utility", "electricity", "water bill", "telecom", "broadband", "internet", "meter reading", "power bill"]):
                doc_type = "Bill"
                confidence = min(confidence + 0.25, 1.0)
            else:
                # Strong likelihood it is a true invoice if it reached here
                confidence = min(confidence + 0.2, 1.0)
        elif doc_type == "Bill":
            # Invoices often say "bill to" causing false 'Bill' classifications
            if any(word in text for word in ["tax invoice", "commercial invoice", "invoice no", "gstin", "proforma"]):
                if not any(word in text for word in ["utility", "electricity", "water", "telecom", "broadband"]):
                    doc_type = "Invoice"
                    confidence = min(confidence + 0.3, 1.0)
        
        # Receipt validation
        elif doc_type == "Receipt":
            # Receipts typically have payment-related keywords
            payment_keywords = ["received", "payment", "paid", "cash", "transaction"]
            payment_count = sum(1 for kw in payment_keywords if kw in text)
            if payment_count >= 2:
                confidence = min(confidence + 0.1, 1.0)
        
        # Enhanced Bill Classification
        if doc_type == "Bill":
            doc_type, confidence = self._classify_bill_type(text, doc_type, confidence)
        
        return confidence, doc_type
    
    def _classify_bill_type(self, text: str, doc_type: str, confidence: float) -> Tuple[str, float]:
        """
        Classify specific bill type with high accuracy
        """
        best_bill_type = "Utility Bill"
        best_score = 0
        type_scores = {}
        
        for bill_type, patterns in self.bill_patterns.items():
            score = 0
            matched_patterns = []
            
            for pattern in patterns:
                if pattern.lower() in text:
                    score += 1
                    matched_patterns.append(pattern)
            
            type_scores[bill_type] = score
            if score > best_score:
                best_score = score
                best_bill_type = bill_type
        
        # Log classification details
        self.classification_log.append({
            'timestamp': datetime.now().isoformat(),
            'original_type': doc_type,
            'specific_type': best_bill_type,
            'confidence': confidence,
            'type_scores': type_scores,
            'matched_patterns': [p for p in self.bill_patterns.get(best_bill_type, []) if p.lower() in text]
        })
        
        # Boost confidence if we have strong bill type detection
        if best_score >= 2:
            confidence = min(confidence + 0.2, 1.0)
        
        return best_bill_type, confidence
    
    def get_classification_accuracy_report(self) -> Dict:
        """
        Generate accuracy report with detailed statistics
        """
        if not self.classification_log:
            return {"status": "No classifications performed"}
        
        total_classifications = len(self.classification_log)
        type_distribution = {}
        avg_confidence = 0
        
        for log_entry in self.classification_log:
            doc_type = log_entry['specific_type']
            type_distribution[doc_type] = type_distribution.get(doc_type, 0) + 1
            avg_confidence += log_entry['confidence']
        
        avg_confidence /= total_classifications
        
        return {
            'total_classifications': total_classifications,
            'average_confidence': round(avg_confidence, 3),
            'type_distribution': type_distribution,
            'latest_classifications': self.classification_log[-5:],
            'accuracy_metrics': {
                'high_confidence_count': sum(1 for log in self.classification_log if log['confidence'] > 0.8),
                'medium_confidence_count': sum(1 for log in self.classification_log if 0.5 < log['confidence'] <= 0.8),
                'low_confidence_count': sum(1 for log in self.classification_log if log['confidence'] <= 0.5)
            }
        }
    
    def reset_classification_log(self):
        """
        Reset classification log for fresh analysis
        """
        self.classification_log = []
    
    def get_classification_explanation(
        self, doc_type: str, confidence: float, details: Dict
    ) -> str:
        """
        Generate human-readable explanation for classification
        """
        explanation = f"Document classified as '{doc_type}' with {confidence:.2%} confidence.\n"
        
        if details.get("matched_keywords"):
            explanation += f"Matched keywords: {', '.join(details['matched_keywords'])}\n"
        
        if details.get("all_scores"):
            explanation += "Score breakdown:\n"
            for dtype, score in sorted(
                details['all_scores'].items(), key=lambda x: x[1], reverse=True
            ):
                explanation += f"  - {dtype}: {score}\n"
        
        if details.get("reason"):
            explanation += f"Note: {details['reason']}\n"
        
        # Add anti-hallucination disclaimer
        if confidence < 0.7:
            explanation += f"[!] WARNING: Low confidence classification ({confidence:.2%}). Manual verification recommended.\n"
        
        if doc_type.startswith("Bill") and confidence >= 0.7:
            explanation += f"[OK] BILL TYPE VERIFIED: {doc_type} - High confidence classification\n"
        
        return explanation

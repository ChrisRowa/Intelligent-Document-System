"""
Hybrid Document Classifier - Combines Rule-Based and ML approaches
Enhanced for maximum accuracy and zero hallucination
"""
import re
import pickle
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import logging

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Weighted keyword registry
# Each entry: (keyword, weight)
# weight 3 = highly discriminative / unique to this type
# weight 2 = multi-word or strong indicator
# weight 1 = general / secondary indicator
# ---------------------------------------------------------------------------
WEIGHTED_KEYWORDS: Dict[str, List[Tuple[str, float]]] = {
    "Invoice": [
        # Unique high-weight identifiers
        ("tax invoice", 3.0), ("proforma invoice", 3.0), ("commercial invoice", 3.0),
        ("invoice number", 3.0), ("invoice no", 3.0), ("invoice #", 3.0),
        ("invoice date", 2.5), ("sales invoice", 2.5), ("purchase invoice", 2.5),
        ("invoice summary", 2.0), ("seller address", 2.0), ("buyer address", 2.0),
        ("payment terms", 2.0), ("bank details", 2.0), ("ifsc code", 2.0),
        ("po number", 2.0), ("purchase order", 2.0), ("total due", 2.0),
        ("invoice", 1.5), ("bill to", 1.5), ("ship to", 1.5),
        ("taxable value", 1.0), ("total tax", 1.0),
    ],
    "Bill": [
        # Utility / service bill indicators
        ("electricity bill", 3.0), ("water bill", 3.0), ("gas bill", 3.0),
        ("phone bill", 3.0), ("mobile bill", 3.0), ("internet bill", 3.0),
        ("credit card bill", 3.0), ("telecom bill", 3.0), ("broadband bill", 3.0),
        ("bill number", 2.5), ("bill date", 2.5), ("billing period", 2.5),
        ("meter reading", 2.5), ("units consumed", 2.5), ("kwh", 2.5),
        ("consumer no", 2.5), ("customer id", 2.0), ("account number", 2.0),
        ("statement of account", 2.0), ("amount due", 2.0), ("total due", 2.0),
        ("bill summary", 2.0), ("service bill", 2.0), ("current charges", 2.0),
        ("fixed charges", 2.0), ("energy charges", 2.0), ("due date", 1.5),
        ("payable amount", 1.5), ("outstanding amount", 1.5), ("billing", 1.5),
        ("service provider", 1.5), ("previous balance", 1.5), ("bill", 1.0),
    ],
    "GST Document": [
        # Highly specific GST markers
        ("goods and services tax", 3.0), ("gstin", 3.0), ("gst invoice", 3.0),
        ("input tax credit", 3.0), ("e-way bill", 3.0), ("eway bill", 3.0),
        ("place of supply", 3.0), ("reverse charge", 3.0), ("gst rate", 3.0),
        ("form gstr", 3.0), ("filing date", 2.5), ("acknowledgment number", 2.5),
        ("central tax", 2.5), ("state tax", 2.5), ("integrated tax", 2.5),
        ("cgst", 2.5), ("sgst", 2.5), ("igst", 2.5), ("hsn", 2.5),
        ("sac code", 2.5), ("taxable value", 2.0), ("taxable supplies", 2.0),
        ("gst summary", 2.0), ("gst bill", 2.0), ("gst number", 2.0),
        ("gstr", 2.0), ("return period", 2.0), ("tax return", 2.0),
        ("gst no", 1.5), ("gst", 1.0),
    ],
    "PAN Card": [
        # PAN card document markers
        ("permanent account number", 3.5), ("income tax department", 3.5),
        ("income tax dept", 3.5), ("govt of india", 3.5), ("permanent account number card", 3.5),
        ("individual pan", 3.0), ("taxpayer", 2.5), ("pan card", 2.5),
        ("p.a.n", 3.0), ("aadhar", 2.0), ("pan status", 2.0),
        ("father's name", 2.5), ("date of birth", 2.5), ("father name", 2.5),
        ("identity card", 2.0), ("signature", 1.5), ("pan", 1.0),
        ("cardholder", 2.0), ("reprint", 1.5), ("verifiable", 1.5),
    ],
}

# Patterns that are STRONG positive signals for a type (regex)
STRONG_PATTERNS: Dict[str, List[str]] = {
    "GST Document": [
        r'[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}',  # GSTIN
        r'FORM\s+GSTR\s*-\s*[1-9A-Z]+',                             # GSTR Form
    ],
    "PAN Card": [
        r'[A-Z]{5}[0-9]{4}[A-Z]{1}',  # PAN number
        r'GOVT\.\s+OF\s+INDIA',       # Govt of India marker
    ],
}

# Words/phrases that CANNOT appear with the classification
DISQUALIFIERS: Dict[str, List[str]] = {
    # If classified as Invoice but has utility bill signals → reclassify as Bill
    "Invoice": ["meter reading", "units consumed", "kwh", "electricity bill",
                 "water bill", "gas bill", "telecom bill", "broadband bill",
                 "statement of account", "consumer no", "billing period"],
}

# Signals that override Invoice → Bill when majority vote
BILL_STRONG_SIGNALS = [
    "electricity", "water supply", "gas connection", "telecom",
    "broadband", "utility bill", "meter reading", "units consumed",
    "kwh", "consumer no", "billing period", "piped gas",
]

# Invoice signals that override Bill → Invoice
INVOICE_STRONG_SIGNALS = [
    "tax invoice", "commercial invoice", "proforma invoice",
    "invoice no", "invoice number", "purchase order", "po number",
    "bank details", "ifsc code",
]


class HybridDocumentClassifier:
    """
    Combines rule-based and ML-based classification for best accuracy.
    Anti-hallucination: only returns types in whitelist, and requires
    strong evidence before committing to a classification.
    """

    def __init__(self, settings: Dict = None, use_ml: bool = True):
        self.settings = settings or {}
        self.use_ml = use_ml
        self.ml_model = None
        self.label_decoder = None
        self.model_dir = Path(__file__).parent / "models"

        # Threshold from settings (defaults to 35% — lower is more permissive)
        self.confidence_threshold = self.settings.get("confidence_threshold", 35) / 100.0

        # Strictly Allowed Types
        self.allowed_types = ["Invoice", "Bill", "GST Document", "PAN Card"]

        if use_ml:
            self._load_ml_model()

    # ------------------------------------------------------------------
    # ML Model Loading
    # ------------------------------------------------------------------
    def _load_ml_model(self):
        """Load pre-trained ML model if available."""
        try:
            model_file = self.model_dir / "document_classifier_model.pkl"
            decoder_file = self.model_dir / "label_decoder.pkl"

            if model_file.exists() and decoder_file.exists():
                with open(model_file, 'rb') as f:
                    self.ml_model = pickle.load(f)
                with open(decoder_file, 'rb') as f:
                    self.label_decoder = pickle.load(f)
                logger.info("[OK] ML model loaded successfully")
            else:
                logger.warning("ML model files not found, using rule-based classification only")
        except Exception as e:
            logger.warning(f"Failed to load ML model: {e}")
            self.ml_model = None

    # ------------------------------------------------------------------
    # Public Classify API
    # ------------------------------------------------------------------
    def classify(self, text: str) -> Tuple[str, float, Dict]:
        """
        Classify document text. Returns (doc_type, confidence, details).
        """
        if not text or len(text.strip()) < 10:
            logger.warning("Insufficient text for classification")
            return "Unknown", 0.0, {"reason": "Insufficient text extracted"}

        logic = self.settings.get("classification_logic", "Hybrid Engine")

        # --- Rule-based only ---
        if logic == "Rule-based (Regex + Keywords)":
            return self._finalize(*self._classify_with_rules(text))

        # --- Deep Learning only ---
        if logic == "Deep Learning (CNN + Transformer)":
            if self.ml_model and self.label_decoder:
                try:
                    ml_type, ml_conf = self._classify_with_ml(text)
                    if ml_type in self.allowed_types:
                        return self._finalize(ml_type, ml_conf, {"method": "ml-only"})
                except Exception as e:
                    logger.error(f"ML mode failed: {e}")
            return self._finalize(*self._classify_with_rules(text))

        # --- Hybrid (Default) ---
        return self._hybrid_classify(text)

    # ------------------------------------------------------------------
    # Hybrid Classification Core
    # ------------------------------------------------------------------
    def _hybrid_classify(self, text: str) -> Tuple[str, float, Dict]:
        rule_type, rule_conf, rule_details = self._classify_with_rules(text)

        ml_type, ml_conf = "Unknown", 0.0
        if self.ml_model and self.label_decoder:
            try:
                ml_type, ml_conf = self._classify_with_ml(text)
            except Exception:
                pass

        # Whitelist enforcement
        if ml_type not in self.allowed_types:
            ml_type, ml_conf = "Unknown", 0.0
        if rule_type not in self.allowed_types:
            rule_type, rule_conf = "Unknown", 0.0

        details = {
            "method": "hybrid",
            "ml_prediction": ml_type,
            "ml_confidence": round(ml_conf, 3),
            "rule_prediction": rule_type,
            "rule_confidence": round(rule_conf, 3),
            "matched_keywords": rule_details.get("matched_keywords", []),
        }

        # Anti-Hallucination: If ML and Rules strongly disagree → trust Rules
        if ml_type != rule_type and ml_type != "Unknown" and rule_type != "Unknown":
            if ml_conf > 0.8 and rule_conf > 0.55:
                logger.warning(
                    f"Conflict: ML={ml_type}({ml_conf:.2f}) vs Rules={rule_type}({rule_conf:.2f}). Trusting Rules."
                )
                return self._finalize(rule_type, rule_conf, {**details, "warning": "conflict→rules"})

        # Agreement
        if ml_type == rule_type and ml_type != "Unknown":
            combined = min(max(ml_conf, rule_conf) * 1.1, 1.0)
            return self._finalize(ml_type, combined, details)

        # Only ML is confident
        if ml_type != "Unknown" and ml_conf > 0.85 and rule_type == "Unknown":
            return self._finalize(ml_type, ml_conf * 0.9, {**details, "bias": "high-conf-ML"})

        # Only Rules are confident
        if rule_type != "Unknown" and rule_conf > 0.70 and ml_conf < 0.45:
            return self._finalize(rule_type, rule_conf, {**details, "bias": "high-conf-Rules"})

        # Pick highest
        final_type, final_conf = (ml_type, ml_conf) if ml_conf >= rule_conf else (rule_type, rule_conf)

        if final_type not in self.allowed_types or final_type == "Unknown":
            return "Unknown", 0.0, {**details, "reason": "No strong evidence for any type"}

        return self._finalize(final_type, final_conf, details)

    # ------------------------------------------------------------------
    # Finalize: Apply threshold + post-processing
    # ------------------------------------------------------------------
    def _finalize(self, doc_type: str, confidence: float, details: Dict) -> Tuple[str, float, Dict]:
        """Apply confidence threshold and return final classification."""
        if doc_type not in self.allowed_types:
            return "Unknown", 0.0, {**details, "reason": "Type not in whitelist"}

        if confidence < self.confidence_threshold:
            return "Unknown", confidence, {**details, "reason": f"Confidence {confidence:.2f} below threshold {self.confidence_threshold:.2f}"}

        return doc_type, round(confidence, 4), details

    # ------------------------------------------------------------------
    # ML Prediction
    # ------------------------------------------------------------------
    def _classify_with_ml(self, text: str) -> Tuple[str, float]:
        """Classify using the trained scikit-learn/sklearn-like ML model."""
        try:
            probabilities = self.ml_model.predict_proba([text])[0]
            predicted_class = self.ml_model.predict([text])[0]
            confidence = float(probabilities[predicted_class])
            doc_type = self.label_decoder[predicted_class]
            return doc_type, confidence
        except Exception as e:
            raise RuntimeError(f"ML prediction failed: {e}")

    # ------------------------------------------------------------------
    # Rule-Based Classification (Weighted Keyword Scoring)
    # ------------------------------------------------------------------
    def _classify_with_rules(self, text: str) -> Tuple[str, float, Dict]:
        """
        Classify using weighted keyword scoring + regex pattern boosts.
        Returns (doc_type, confidence, details).
        """
        text_lower = text.lower()
        text_upper = text.upper()

        scores: Dict[str, float] = {}
        matched_keywords: Dict[str, List[str]] = {}

        for doc_type, kw_list in WEIGHTED_KEYWORDS.items():
            total = 0.0
            hits: List[str] = []
            for keyword, weight in kw_list:
                if keyword.lower() in text_lower:
                    total += weight
                    hits.append(keyword)
            scores[doc_type] = total
            matched_keywords[doc_type] = hits

        # Regex pattern boosts
        for doc_type, patterns in STRONG_PATTERNS.items():
            for pat in patterns:
                if re.search(pat, text_upper):
                    scores[doc_type] = scores.get(doc_type, 0) + 4.0
                    logger.debug(f"Pattern boost for {doc_type}: +4.0")

        if not scores or max(scores.values()) == 0:
            return "Unknown", 0.0, {"method": "rule-based", "reason": "No keywords matched"}

        best_type = max(scores, key=scores.get)
        best_score = scores[best_type]
        total_score = sum(scores.values())

        # Normalize confidence: weight-based score / total, scaled 0-1
        raw_confidence = (best_score / total_score) if total_score > 0 else 0.0
        # Absolute score bonus (more matches → higher confidence)
        confidence = min(raw_confidence + (best_score * 0.03), 1.0)

        # -- Disambiguation: Invoice vs Bill --
        if best_type == "Invoice":
            bill_signals = sum(1 for s in BILL_STRONG_SIGNALS if s in text_lower)
            invoice_signals = sum(1 for s in INVOICE_STRONG_SIGNALS if s in text_lower)
            if bill_signals > invoice_signals:
                logger.debug("Reclassifying Invoice→Bill due to utility signals")
                best_type = "Bill"
                confidence = min(confidence + 0.15, 1.0)

        elif best_type == "Bill":
            invoice_signals = sum(1 for s in INVOICE_STRONG_SIGNALS if s in text_lower)
            bill_utility_signals = sum(1 for s in BILL_STRONG_SIGNALS if s in text_lower)
            if invoice_signals > bill_utility_signals:
                logger.debug("Reclassifying Bill→Invoice due to invoice signals")
                best_type = "Invoice"
                confidence = min(confidence + 0.10, 1.0)

        # Whitelist enforcement
        if best_type not in self.allowed_types:
            return "Unknown", 0.0, {"method": "rule-based", "reason": "Best type not in whitelist", "all_scores": scores}

        return best_type, confidence, {
            "method": "rule-based",
            "matched_keywords": matched_keywords.get(best_type, []),
            "all_scores": {k: round(v, 2) for k, v in scores.items()},
        }

    def _get_matched_keywords(self, text: str, doc_type: str) -> List[str]:
        """Return keywords matched for a specific document type."""
        text_lower = text.lower()
        return [kw for kw, _ in WEIGHTED_KEYWORDS.get(doc_type, []) if kw.lower() in text_lower]


# Aliases for backward compatibility
class DocumentClassifierML(HybridDocumentClassifier):
    """ML-enabled hybrid classifier."""
    def __init__(self, settings: Dict = None):
        super().__init__(settings=settings, use_ml=True)


class DocumentClassifierRule(HybridDocumentClassifier):
    """Rule-based only classifier (no ML)."""
    def __init__(self):
        super().__init__(use_ml=False)

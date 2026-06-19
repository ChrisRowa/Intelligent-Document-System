"""
GST Document Information Extractor
Extracts all fields from GST/Tax Invoice documents
"""
import re
from typing import Dict, List, Optional
import logging
from extractors.base_extractor import BaseExtractor

logger = logging.getLogger(__name__)


class GSTExtractor(BaseExtractor):
    """
    Extracts information from GST documents (tax invoices, GST bills, etc.)
    All helper methods are self-contained to avoid AttributeError.
    """

    def __init__(self):
        super().__init__()
        self.required_fields = ['gstin', 'total_amount']

    def extract(self, text: str) -> Dict:
        """
        Extract GST document information from text.
        Returns dict with all GST fields + extraction_confidence.
        """
        extracted = {
            'gstin':            self._extract_gstin(text),
            'invoice_number':   self._extract_invoice_number(text),
            'invoice_date':     self._extract_invoice_date(text),
            'vendor_name':      self._extract_vendor_name(text),
            'vendor_gstin':     self._extract_vendor_gstin(text),
            'customer_gstin':   self._extract_customer_gstin(text),
            'place_of_supply':  self._extract_place_of_supply(text),
            'taxable_amount':   self._extract_taxable_amount(text),
            'cgst':             self._extract_cgst(text),
            'sgst':             self._extract_sgst(text),
            'igst':             self._extract_igst(text),
            'total_amount':     self._extract_total_amount(text),
            'hsn_codes':        self._extract_hsn_codes(text),
        }

        confidence = self.calculate_confidence(extracted, self.required_fields)
        extracted['extraction_confidence'] = confidence

        logger.info(f"GST document extraction completed with confidence: {confidence:.2f}")
        return extracted

    # ------------------------------------------------------------------ #
    # Primary GSTIN extraction                                             #
    # ------------------------------------------------------------------ #
    def _extract_gstin(self, text: str) -> str:
        """Extract the first/primary GSTIN found in the document."""
        return self.extract_gstin(text) or ""

    def _extract_vendor_gstin(self, text: str) -> str:
        """Extract the vendor/seller GSTIN (usually near 'Seller'/'Supplier')."""
        lines = text.split('\n')
        seller_kws = ['seller', 'vendor', 'from', 'supplier', 'sold by']
        for i, line in enumerate(lines[:25]):
            if any(kw in line.lower() for kw in seller_kws):
                for j in range(max(0, i - 1), min(i + 6, len(lines))):
                    gstin = self.extract_gstin(lines[j])
                    if gstin:
                        return gstin
        # Fallback: first GSTIN in document
        all_gstins = re.findall(
            r'[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}',
            text.upper()
        )
        return all_gstins[0] if all_gstins else ""

    def _extract_customer_gstin(self, text: str) -> str:
        """Extract the customer/buyer GSTIN."""
        buyer_kws = ['buyer', 'bill to', 'customer', 'ship to', 'receiver', 'consignee']
        lines = text.split('\n')
        for i, line in enumerate(lines):
            if any(kw in line.lower() for kw in buyer_kws):
                for j in range(i, min(i + 7, len(lines))):
                    gstin = self.extract_gstin(lines[j])
                    if gstin:
                        return gstin
        all_gstins = re.findall(
            r'[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}',
            text.upper()
        )
        return all_gstins[1] if len(all_gstins) > 1 else ""

    # ------------------------------------------------------------------ #
    # Invoice number & date                                                #
    # ------------------------------------------------------------------ #
    def _extract_invoice_number(self, text: str) -> str:
        """Extract invoice/bill number."""
        labels = [
            'invoice no', 'invoice number', 'invoice #', 'inv no', 'inv#',
            'bill no', 'bill number', 'voucher no', 'voucher number',
            'ref no', 'reference no', 'document no'
        ]
        val = self.find_field_value(text, labels)
        if not val:
            m = re.search(r'(?:invoice|inv|bill)[.\s#:]*([A-Z0-9\-/]{3,20})', text, re.IGNORECASE)
            if m:
                val = m.group(1).strip()
        return val or ""

    def _extract_invoice_date(self, text: str) -> str:
        """Extract invoice date."""
        labels = ['invoice date', 'bill date', 'date', 'dated', 'doc date']
        val = self.find_field_value(text, labels)
        if not val:
            dates = self.extract_dates(text)
            val = dates[0] if dates else ""
        return val or ""

    # ------------------------------------------------------------------ #
    # Vendor name                                                          #
    # ------------------------------------------------------------------ #
    def _extract_vendor_name(self, text: str) -> str:
        """Extract the vendor/company name (usually the first non-trivial line)."""
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        skip_kws = ['invoice', 'bill', 'receipt', 'tax', 'gst', 'gstin', 'govt']
        for line in lines[:10]:
            if len(line) < 3:
                continue
            if any(kw in line.lower() for kw in skip_kws):
                continue
            if re.search(r'[0-9]{2}[A-Z]{5}[0-9]{4}', line.upper()):
                continue
            return line
        return ""

    # ------------------------------------------------------------------ #
    # Place of supply                                                      #
    # ------------------------------------------------------------------ #
    def _extract_place_of_supply(self, text: str) -> str:
        """Extract place of supply."""
        labels = ['place of supply', 'place of delivery', 'state of supply']
        val = self.find_field_value(text, labels)
        return val or ""

    # ------------------------------------------------------------------ #
    # Tax components                                                       #
    # ------------------------------------------------------------------ #
    def _extract_tax_component(self, text: str, tax_type: str) -> float:
        """Generic helper to extract a GST tax component amount."""
        # Handles patterns like: "CGST @ 9%  100.00" or "CGST: 100.00"
        pattern = (
            rf'{re.escape(tax_type)}'
            r'\s*(?:@\s*[\d.]+%)?\s*[:\-=]?\s*'
            r'(?:Rs\.?|INR|₹)?'
            r'\s*(([\d,]+(?:\.\d{1,2})?))'
        )
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            try:
                return float(matches[-1][0].replace(',', ''))
            except ValueError:
                pass
        return 0.0

    def _extract_cgst(self, text: str) -> float:
        """Extract CGST amount."""
        return self._extract_tax_component(text, 'CGST')

    def _extract_sgst(self, text: str) -> float:
        """Extract SGST amount."""
        return self._extract_tax_component(text, 'SGST')

    def _extract_igst(self, text: str) -> float:
        """Extract IGST amount."""
        return self._extract_tax_component(text, 'IGST')

    def _extract_taxable_amount(self, text: str) -> float:
        """Extract taxable / subtotal amount."""
        labels = ['taxable amount', 'taxable value', 'subtotal', 'sub total',
                  'net amount', 'assessable value', 'basic amount']
        val = self.find_field_value(text, labels)
        if val:
            try:
                return float(re.sub(r'[^\d.]', '', val.replace(',', '')))
            except ValueError:
                pass
        return 0.0

    def _extract_total_amount(self, text: str) -> float:
        """Extract total invoice amount."""
        labels = ['total', 'grand total', 'amount payable', 'net payable',
                  'invoice amount', 'total amount', 'amount due']
        val = self.find_field_value(text, labels)
        if val:
            try:
                cleaned = re.sub(r'[^\d.]', '', val.replace(',', ''))
                if cleaned:
                    return float(cleaned)
            except ValueError:
                pass
        # Fallback: largest numeric amount
        amounts = self.extract_amounts(text)
        return max(amounts) if amounts else 0.0

    # ------------------------------------------------------------------ #
    # HSN / SAC codes                                                      #
    # ------------------------------------------------------------------ #
    def _extract_hsn_codes(self, text: str) -> List[str]:
        """Extract HSN or SAC codes (4-8 digit numeric codes)."""
        pattern = r'(?:hsn|sac)(?:[\s/]*code)?[\s:\-=]*([\d]{4,8})'
        matches = re.findall(pattern, text, re.IGNORECASE)
        return list(set(matches))[:10]

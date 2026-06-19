"""
Data Validation Module
Validates extracted information against business rules
"""
import re
from datetime import datetime
from typing import Dict, List, Tuple
import logging
from config import VALIDATION_RULES

logger = logging.getLogger(__name__)


class DataValidator:
    """
    Validates extracted data from documents
    """
    
    def __init__(self, settings: Dict = None):
        self.settings = settings or {}
        self.validation_rules = self.settings.get("validation_rules", VALIDATION_RULES)
    
    def validate(self, doc_type: str, extracted_data: Dict) -> Tuple[bool, List[str]]:
        """
        Validate extracted data based on document type
        
        Args:
            doc_type: Type of document
            extracted_data: Dictionary of extracted fields
            
        Returns:
            Tuple of (is_valid, list_of_errors)
        """
        errors = []
        
        # Call appropriate validation method based on document type
        if doc_type == "Invoice":
            errors = self._validate_invoice(extracted_data)
        elif doc_type.startswith("Bill") or doc_type in [
            "Electricity Bill", "Water Bill", "Gas Bill", "Phone/Mobile Bill",
            "Internet Bill", "Credit Card Bill", "Insurance Bill",
            "Rent/Lease Bill", "Subscription Bill", "Utility Bill"
        ]:
            errors = self._validate_bill(extracted_data)
        elif doc_type == "Receipt":
            errors = self._validate_receipt(extracted_data)
        elif doc_type == "PAN Card":
            errors = self._validate_pan_card(extracted_data)
        elif doc_type == "GST Document":
            errors = self._validate_gst_document(extracted_data)
        
        is_valid = len(errors) == 0
        
        if is_valid:
            logger.info(f"{doc_type} validation passed")
        else:
            logger.warning(f"{doc_type} validation failed with {len(errors)} errors")
        
        return is_valid, errors
    
    def _validate_invoice(self, data: Dict) -> List[str]:
        """Validate invoice data - lenient for OCR extraction"""
        errors = []
        
        # Invoice number: warning only (OCR may miss it)
        if not data.get('invoice_number'):
            pass  # Warning only - don't fail
        
        if not data.get('invoice_date'):
            pass  # Warning only
        elif not self._validate_date(str(data['invoice_date'])):
            pass  # Warning only
        
        # Amount: only fail if negative
        if data.get('total_amount') is not None and data['total_amount'] < 0:
            errors.append("Total amount cannot be negative")
        
        return errors
    
    def _validate_bill(self, data: Dict) -> List[str]:
        """Validate bill data - lenient for OCR-extracted documents"""
        errors = []
        warnings = []
        
        # Bill number and date are warnings (OCR may miss them)
        if not data.get('bill_number'):
            warnings.append("Bill number not detected (OCR extraction may have missed it)")
        
        if not data.get('bill_date'):
            warnings.append("Bill date not detected")
        
        # Total amount: only hard error if it's explicitly wrong
        total = data.get('total_amount', 0)
        if total is not None and total < 0:
            errors.append("Total amount cannot be negative")
        
        # Due date (optional)
        if data.get('due_date'):
            if not self._validate_date(str(data['due_date'])):
                warnings.append(f"Due date format unrecognized: {data['due_date']}")
        
        return errors  # Only return hard errors; warnings logged separately
    
    def _validate_receipt(self, data: Dict) -> List[str]:
        """Validate receipt data - lenient for OCR"""
        errors = []
        
        # Amount: only error if negative
        if data.get('amount') is not None and data['amount'] < 0:
            errors.append("Amount cannot be negative")
        
        return errors
    
    def _validate_pan_card(self, data: Dict) -> List[str]:
        """Validate PAN card data"""
        errors = []
        
        # PAN format check only if detected — missing PAN is a warning not failure
        pan = data.get('pan_number', '')
        if pan and not self._validate_pan(pan):
            errors.append(f"Invalid PAN number format: {pan}")
        
        # Name and DOB are optional — OCR often misses from PAN card images
        # No hard error for missing name
        
        return errors
    
    def _validate_gst_document(self, data: Dict) -> List[str]:
        """Validate GST document - lenient for OCR-extracted documents"""
        errors = []
        
        # GSTIN: format check only if present
        gstin = data.get('gstin', '')
        if gstin and not self._validate_gstin(str(gstin)):
            errors.append(f"Invalid GSTIN format: {gstin}")
        
        # Amount cannot be negative
        if data.get('total_amount') is not None and data['total_amount'] < 0:
            errors.append("Total amount cannot be negative")
        
        # Cannot have both CGST/SGST and IGST
        cgst = data.get('cgst', 0) or 0
        sgst = data.get('sgst', 0) or 0
        igst = data.get('igst', 0) or 0
        if (cgst > 0 or sgst > 0) and igst > 0:
            errors.append("Cannot have both CGST/SGST and IGST")
        
        return errors
    
    def _validate_pan(self, pan: str) -> bool:
        """
        Validate PAN number format
        Format: AAAAA9999A
        """
        if not pan or len(pan) != 10:
            return False
        
        pattern = self.validation_rules['PAN']['pattern']
        return bool(re.match(pattern, pan.upper()))
    
    def _validate_gstin(self, gstin: str) -> bool:
        """
        Validate GSTIN format
        Format: 99AAAAA9999A9Z9
        """
        if not gstin or len(gstin) != 15:
            return False
        
        pattern = self.validation_rules['GSTIN']['pattern']
        return bool(re.match(pattern, gstin.upper()))
    
    def _validate_date(self, date_str: str) -> bool:
        """
        Validate date string against known formats
        
        Args:
            date_str: Date string to validate
            
        Returns:
            True if valid date format
        """
        if not date_str:
            return False
        
        # Try parsing with different formats
        for fmt in self.validation_rules['date_formats']:
            try:
                datetime.strptime(date_str.strip(), fmt)
                return True
            except ValueError:
                continue
        
        return False
    
    def validate_amount(self, amount: float, min_value: float = 0.0, 
                       max_value: float = None) -> Tuple[bool, str]:
        """
        Validate amount value
        
        Args:
            amount: Amount to validate
            min_value: Minimum allowed value
            max_value: Maximum allowed value (optional)
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if amount < min_value:
            return False, f"Amount {amount} is below minimum {min_value}"
        
        if max_value is not None and amount > max_value:
            return False, f"Amount {amount} exceeds maximum {max_value}"
        
        return True, ""
    
    def cross_validate_documents(self, documents: List[Dict]) -> Dict:
        """
        Perform cross-document validation
        Useful for detecting duplicates, inconsistencies
        
        Args:
            documents: List of processed documents
            
        Returns:
            Dictionary with validation results and warnings
        """
        results = {
            'duplicates': [],
            'inconsistencies': [],
            'warnings': []
        }
        
        # Check for duplicate invoice/bill numbers
        seen_numbers = {}
        
        for doc in documents:
            doc_type = doc.get('document_type')
            
            # Get identifying number based on document type
            number_field = {
                'Invoice': 'invoice_number',
                'Bill': 'bill_number',
                'Receipt': 'receipt_number',
                'GST Document': 'invoice_number'
            }.get(doc_type)
            
            if number_field:
                number = doc.get(number_field)
                if number:
                    key = f"{doc_type}:{number}"
                    if key in seen_numbers:
                        results['duplicates'].append({
                            'type': doc_type,
                            'number': number,
                            'files': [seen_numbers[key], doc.get('file_name')]
                        })
                    else:
                        seen_numbers[key] = doc.get('file_name')
        
        # Log results
        if results['duplicates']:
            logger.warning(f"Found {len(results['duplicates'])} duplicate documents")
        
        return results

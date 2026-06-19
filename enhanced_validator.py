"""
Enhanced Data Validation Module with Anti-Hallucination Features
Validates extracted information against business rules with detailed logging
"""
import re
from datetime import datetime
from typing import Dict, List, Tuple
import logging
from config import VALIDATION_RULES

logger = logging.getLogger(__name__)


class EnhancedDataValidator:
    """
    Enhanced data validator with anti-hallucination measures
    """
    
    def __init__(self, settings: Dict = None):
        self.settings = settings or {}
        self.validation_rules = self.settings.get("validation_rules", VALIDATION_RULES)
        self.validation_log = []
    
    def validate(self, doc_type: str, extracted_data: Dict) -> Tuple[bool, List[str], Dict]:
        """
        Enhanced validation with detailed logging and anti-hallucination
        
        Args:
            doc_type: Type of document
            extracted_data: Dictionary of extracted fields
            
        Returns:
            Tuple of (is_valid, list_of_errors, validation_details)
        """
        errors = []
        warnings = []
        validation_details = {
            'validation_timestamp': datetime.now().isoformat(),
            'document_type': doc_type,
            'field_validations': {},
            'overall_confidence': 0.0,
            'anti_hallucination_checks': {}
        }
        
        # Call appropriate validation method based on document type
        if doc_type == "Invoice":
            errors, warnings, field_validations = self._validate_invoice_enhanced(extracted_data)
        elif doc_type.startswith("Bill"):  # Handle all bill types
            errors, warnings, field_validations = self._validate_bill_enhanced(extracted_data, doc_type)
        elif doc_type == "Receipt":
            errors, warnings, field_validations = self._validate_receipt_enhanced(extracted_data)
        elif doc_type == "PAN Card":
            errors, warnings, field_validations = self._validate_pan_card_enhanced(extracted_data)
        elif doc_type == "GST Document":
            errors, warnings, field_validations = self._validate_gst_document_enhanced(extracted_data)
        else:
            errors, warnings, field_validations = self._validate_unknown_document(extracted_data)
        
        validation_details['field_validations'] = field_validations
        validation_details['errors'] = errors
        validation_details['warnings'] = warnings
        
        # Calculate overall confidence
        total_fields = len(field_validations)
        valid_fields = sum(1 for v in field_validations.values() if v.get('is_valid', False))
        validation_details['overall_confidence'] = valid_fields / total_fields if total_fields > 0 else 0.0
        
        # Anti-hallucination checks
        validation_details['anti_hallucination_checks'] = self._perform_anti_hallucination_checks(
            extracted_data, doc_type
        )
        
        # Log validation results
        self.validation_log.append(validation_details)
        
        is_valid = len(errors) == 0
        
        if is_valid:
            logger.info(f"Validation passed for {doc_type} with confidence {validation_details['overall_confidence']:.2f}")
        else:
            logger.warning(f"Validation failed for {doc_type}: {errors}")
        
        return is_valid, errors + warnings, validation_details
    
    def _validate_bill_enhanced(self, data: Dict, bill_type: str) -> Tuple[List[str], List[str], Dict]:
        """Enhanced bill validation with type-specific checks"""
        errors = []
        warnings = []
        field_validations = {}
        
        # Required fields for bills
        required_fields = ['bill_number', 'bill_date', 'total_amount', 'bill_type']
        
        for field in required_fields:
            value = data.get(field, '')
            is_valid = bool(value and str(value).strip())
            
            field_validations[field] = {
                'value': str(value)[:50] + '...' if len(str(value)) > 50 else str(value),
                'is_valid': is_valid,
                'validation_type': 'required_field_check'
            }
            
            if not is_valid:
                errors.append(f"Missing required field: {field}")
        
        # Bill type specific validation
        if 'bill_type' in data:
            expected_patterns = self._get_bill_type_patterns(bill_type)
            extracted_text = str(data.get('biller_name', '') + ' ' + data.get('customer_name', ''))
            
            pattern_matches = sum(1 for pattern in expected_patterns if pattern.lower() in extracted_text.lower())
            field_validations['bill_type_verification'] = {
                'expected_patterns': expected_patterns,
                'pattern_matches': pattern_matches,
                'is_valid': pattern_matches >= 1,
                'validation_type': 'bill_type_pattern_check'
            }
            
            if pattern_matches == 0:
                warnings.append(f"Bill type '{bill_type}' doesn't match expected patterns")
        
        # Amount validation
        if 'total_amount' in data:
            amount = data['total_amount']
            try:
                amount_float = float(amount)
                is_valid_amount = amount_float > 0 and amount_float < 1000000  # Reasonable range
                
                field_validations['amount_reasonableness'] = {
                    'amount': amount_float,
                    'is_valid': is_valid_amount,
                    'validation_type': 'amount_range_check'
                }
                
                if not is_valid_amount:
                    if amount_float <= 0:
                        errors.append("Bill amount must be positive")
                    else:
                        warnings.append(f"Unusually high bill amount: {amount_float}")
            
            except (ValueError, TypeError):
                errors.append("Invalid bill amount format")
        
        # Date validation
        if 'bill_date' in data:
            date_validation = self._validate_date_field(data['bill_date'])
            field_validations['bill_date_validation'] = date_validation
            
            if not date_validation['is_valid']:
                errors.append(f"Invalid bill date: {data['bill_date']}")
        
        # Due date validation
        if 'due_date' in data and data['due_date']:
            due_date_validation = self._validate_date_field(data['due_date'])
            field_validations['due_date_validation'] = due_date_validation
            
            if not due_date_validation['is_valid']:
                warnings.append(f"Invalid due date: {data['due_date']}")
        
        return errors, warnings, field_validations
    
    def _get_bill_type_patterns(self, bill_type: str) -> List[str]:
        """Get expected patterns for specific bill type"""
        from config import BILL_TYPE_PATTERNS
        return BILL_TYPE_PATTERNS.get(bill_type, [])
    
    def _validate_date_field(self, date_str: str) -> Dict:
        """Validate date field"""
        date_formats = [
            '%d-%m-%Y', '%d/%m/%Y', '%d-%m-%y', '%d/%m/%y',
            '%Y-%m-%d', '%d %b %Y', '%d %B %Y'
        ]
        
        for fmt in date_formats:
            try:
                parsed_date = datetime.strptime(date_str, fmt)
                # Check if date is reasonable (not too far in future or past)
                today = datetime.now()
                days_diff = abs((parsed_date - today).days)
                
                is_reasonable = days_diff <= 365  # Within 1 year
                
                return {
                    'value': date_str,
                    'parsed_date': parsed_date.isoformat(),
                    'is_valid': True,
                    'is_reasonable': is_reasonable,
                    'validation_type': 'date_format_check'
                }
            except ValueError:
                continue
        
        return {
            'value': date_str,
            'is_valid': False,
            'validation_type': 'date_format_check'
        }
    
    def _perform_anti_hallucination_checks(self, data: Dict, doc_type: str) -> Dict:
        """Perform anti-hallucination validation checks"""
        checks = {
            'empty_fields': [],
            'suspicious_patterns': [],
            'data_consistency': {},
            'confidence_warnings': []
        }
        
        # Check for empty or placeholder values
        for field, value in data.items():
            if not value or str(value).strip() in ['', 'N/A', 'NULL', 'None', 'unknown']:
                checks['empty_fields'].append(field)
        
        # Check for suspicious patterns
        text_fields = [str(v) for v in data.values() if isinstance(v, str)]
        for text in text_fields:
            if len(text) > 0 and text.isupper() and len(text) < 3:
                checks['suspicious_patterns'].append(f"Suspicious short uppercase text: {text}")
            elif text.count(' ') > len(text.split()) * 0.8:  # Too many spaces
                checks['suspicious_patterns'].append(f"Suspicious spacing pattern in: {text[:50]}")
        
        # Data consistency checks
        if doc_type.startswith("Bill"):
            # Check if bill type matches extracted content
            bill_type = data.get('bill_type', '')
            biller_name = data.get('biller_name', '')
            
            if bill_type and biller_name:
                consistency_score = self._calculate_bill_type_consistency(bill_type, biller_name)
                checks['data_consistency']['bill_type_match'] = {
                    'bill_type': bill_type,
                    'biller_name': biller_name,
                    'consistency_score': consistency_score,
                    'is_consistent': consistency_score > 0.3
                }
        
        # Confidence warnings
        extraction_confidence = data.get('extraction_confidence', 0)
        if extraction_confidence < 0.5:
            checks['confidence_warnings'].append(f"Low extraction confidence: {extraction_confidence}")
        
        return checks
    
    def _calculate_bill_type_consistency(self, bill_type: str, biller_name: str) -> float:
        """Calculate consistency score between bill type and biller name"""
        if not bill_type or not biller_name:
            return 0.0
        
        bill_type_lower = bill_type.lower()
        biller_name_lower = biller_name.lower()
        
        # Simple keyword matching for consistency
        if 'electricity' in bill_type_lower and any(kw in biller_name_lower for kw in ['electricity', 'power', 'energy']):
            return 0.8
        elif 'water' in bill_type_lower and any(kw in biller_name_lower for kw in ['water', 'municipal']):
            return 0.8
        elif 'phone' in bill_type_lower and any(kw in biller_name_lower for kw in ['phone', 'mobile', 'telecom']):
            return 0.8
        elif 'internet' in bill_type_lower and any(kw in biller_name_lower for kw in ['internet', 'broadband', 'wifi']):
            return 0.8
        elif 'gas' in bill_type_lower and any(kw in biller_name_lower for kw in ['gas', 'lpg', 'png']):
            return 0.8
        
        return 0.2  # Low consistency for unknown patterns
    
    def _validate_invoice_enhanced(self, data: Dict) -> Tuple[List[str], List[str], Dict]:
        """Enhanced invoice validation"""
        errors = []
        warnings = []
        field_validations = {}
        
        # Similar structure as bill validation but invoice-specific
        required_fields = ['invoice_number', 'invoice_date', 'total_amount']
        
        for field in required_fields:
            value = data.get(field, '')
            is_valid = bool(value and str(value).strip())
            field_validations[field] = {
                'value': str(value)[:50] if len(str(value)) <= 50 else str(value)[:50] + '...',
                'is_valid': is_valid,
                'validation_type': 'required_field_check'
            }
            
            if not is_valid:
                errors.append(f"Missing required field: {field}")
        
        return errors, warnings, field_validations
    
    def _validate_receipt_enhanced(self, data: Dict) -> Tuple[List[str], List[str], Dict]:
        """Enhanced receipt validation"""
        errors = []
        warnings = []
        field_validations = {}
        
        # Receipt-specific validation
        required_fields = ['receipt_number', 'receipt_date', 'total_amount']
        
        for field in required_fields:
            value = data.get(field, '')
            is_valid = bool(value and str(value).strip())
            field_validations[field] = {
                'value': str(value)[:50] if len(str(value)) <= 50 else str(value)[:50] + '...',
                'is_valid': is_valid,
                'validation_type': 'required_field_check'
            }
            
            if not is_valid:
                errors.append(f"Missing required field: {field}")
        
        return errors, warnings, field_validations
    
    def _validate_pan_card_enhanced(self, data: Dict) -> Tuple[List[str], List[str], Dict]:
        """Enhanced PAN card validation"""
        errors = []
        warnings = []
        field_validations = {}
        
        # PAN number validation
        pan_number = data.get('pan_number', '')
        if pan_number:
            pan_pattern = r'^[A-Z]{5}[0-9]{4}[A-Z]{1}$'
            is_valid_pan = bool(re.match(pan_pattern, pan_number))
            
            field_validations['pan_number_format'] = {
                'value': pan_number,
                'is_valid': is_valid_pan,
                'validation_type': 'pan_format_check'
            }
            
            if not is_valid_pan:
                errors.append(f"Invalid PAN number format: {pan_number}")
        else:
            errors.append("PAN number not found")
        
        return errors, warnings, field_validations
    
    def _validate_gst_document_enhanced(self, data: Dict) -> Tuple[List[str], List[str], Dict]:
        """Enhanced GST document validation"""
        errors = []
        warnings = []
        field_validations = {}
        
        # GSTIN validation
        gstin = data.get('gstin', '')
        if gstin:
            gstin_pattern = r'^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$'
            is_valid_gstin = bool(re.match(gstin_pattern, gstin))
            
            field_validations['gstin_format'] = {
                'value': gstin,
                'is_valid': is_valid_gstin,
                'validation_type': 'gstin_format_check'
            }
            
            if not is_valid_gstin:
                errors.append(f"Invalid GSTIN format: {gstin}")
        else:
            errors.append("GSTIN not found")
        
        return errors, warnings, field_validations
    
    def _validate_unknown_document(self, data: Dict) -> Tuple[List[str], List[str], Dict]:
        """Validation for unknown documents"""
        errors = []
        warnings = []
        field_validations = {}
        
        # Basic validation for unknown documents
        if not data.get('extracted_text_preview'):
            errors.append("No text extracted from document")
        
        return errors, warnings, field_validations
    
    def get_validation_report(self) -> Dict:
        """Generate comprehensive validation report"""
        if not self.validation_log:
            return {"status": "No validations performed"}
        
        total_validations = len(self.validation_log)
        successful_validations = sum(1 for log in self.validation_log if len(log.get('errors', [])) == 0)
        
        document_type_stats = {}
        confidence_distribution = {'high': 0, 'medium': 0, 'low': 0}
        
        for log_entry in self.validation_log:
            doc_type = log_entry.get('document_type', 'Unknown')
            document_type_stats[doc_type] = document_type_stats.get(doc_type, 0) + 1
            
            confidence = log_entry.get('overall_confidence', 0)
            if confidence > 0.8:
                confidence_distribution['high'] += 1
            elif confidence > 0.5:
                confidence_distribution['medium'] += 1
            else:
                confidence_distribution['low'] += 1
        
        return {
            'total_validations': total_validations,
            'success_rate': successful_validations / total_validations if total_validations > 0 else 0,
            'document_type_distribution': document_type_stats,
            'confidence_distribution': confidence_distribution,
            'latest_validations': self.validation_log[-5:],
            'anti_hallucination_summary': self._generate_anti_hallucination_summary()
        }
    
    def _generate_anti_hallucination_summary(self) -> Dict:
        """Generate summary of anti-hallucination checks"""
        total_empty_fields = sum(len(log.get('anti_hallucination_checks', {}).get('empty_fields', [])) 
                               for log in self.validation_log)
        total_suspicious_patterns = sum(len(log.get('anti_hallucination_checks', {}).get('suspicious_patterns', [])) 
                                       for log in self.validation_log)
        total_confidence_warnings = sum(len(log.get('anti_hallucination_checks', {}).get('confidence_warnings', [])) 
                                      for log in self.validation_log)
        
        return {
            'total_empty_fields_detected': total_empty_fields,
            'total_suspicious_patterns_detected': total_suspicious_patterns,
            'total_confidence_warnings': total_confidence_warnings,
            'hallucination_risk_score': (total_suspicious_patterns + total_confidence_warnings) / len(self.validation_log) if self.validation_log else 0
        }
    
    def reset_validation_log(self):
        """Reset validation log for fresh analysis"""
        self.validation_log = []

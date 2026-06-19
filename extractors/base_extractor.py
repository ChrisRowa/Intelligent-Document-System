"""
Base extractor class for all document types
"""
import re
from typing import Dict, Optional, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class BaseExtractor:
    """
    Base class for document-specific extractors
    """
    
    def __init__(self):
        self.date_patterns = [
            r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}',
            r'\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{2,4}',
            r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{2,4}',
            r'\d{4}-\d{2}-\d{2}'
        ]
        
        # More robust amount pattern to handle groups and symbols
        self.amount_pattern = r'(?:Rs\.?|INR|₹|Total|Amount)?[\s:]*((\d{1,3}(?:,\d{3})*|\d+)(?:\.\d{2})?)'
    
    def extract_dates(self, text: str) -> List[str]:
        """Extract all dates from text"""
        dates = []
        for pattern in self.date_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            dates.extend(matches)
        return list(set(dates)) # Return unique dates
    
    def extract_amounts(self, text: str) -> List[float]:
        """Extract all monetary amounts from text"""
        matches = re.findall(self.amount_pattern, text, re.IGNORECASE)
        amounts = []
        for match in matches:
            val_str = match[0] # The captured group
            try:
                # Remove commas and convert to float
                amount = float(val_str.replace(',', ''))
                if amount > 0:
                    amounts.append(amount)
            except ValueError:
                continue
        return sorted(list(set(amounts)), reverse=True)
    
    def extract_emails(self, text: str) -> List[str]:
        """Extract email addresses from text"""
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        return list(set(re.findall(email_pattern, text, re.IGNORECASE)))
    
    def extract_phone_numbers(self, text: str) -> List[str]:
        """Extract phone numbers from text"""
        phone_pattern = r'(?:\+91|0)?[6-9]\d{9}'
        return list(set(re.findall(phone_pattern, text)))
    
    def extract_pan_number(self, text: str) -> Optional[str]:
        """Extract PAN number from text"""
        pan_pattern = r'[A-Z]{5}[0-9]{4}[A-Z]{1}'
        matches = re.findall(pan_pattern, text.upper())
        return matches[0] if matches else None
    
    def extract_gstin(self, text: str) -> Optional[str]:
        """Extract GSTIN from text"""
        gstin_pattern = r'[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}'
        matches = re.findall(gstin_pattern, text.upper())
        return matches[0] if matches else None
    
    def find_field_value(self, text: str, field_labels: List[str]) -> Optional[str]:
        """Find value associated with a field label with fuzzy mapping and robust noise cleaning"""
        for label in field_labels:
            # Enhanced pattern: handles label, optional punctuation, optional whitespace, then captures till end of line or major separator
            # Avoids capturing '|' and other OCR noise characters
            pattern = rf'{re.escape(label)}\s*[:\-=_ ]?\s*([^\n\r|;]+)'
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                val = match.group(1).strip()
                # Advanced cleaning: remove common OCR artifacts at start/end
                val = re.sub(r'^[ :.=\-|\\/_]+', '', val)
                val = re.sub(r'[ :.=\-|\\/_]+$', '', val)
                
                # Check for "noise" values (single chars or purely punctuation)
                if len(val) > 1 and any(c.isalnum() for c in val):
                    return val
        return None
    
    def calculate_confidence(self, extracted_fields: Dict, required_fields: List[str]) -> float:
        """
        Calculate confidence score based on extracted fields
        
        Args:
            extracted_fields: Dictionary of extracted fields
            required_fields: List of required field names
            
        Returns:
            Confidence score (0-1)
        """
        if not required_fields:
            return 1.0
        
        found = sum(
            1 for field in required_fields
            if extracted_fields.get(field) and extracted_fields[field] != ""
        )
        
        return found / len(required_fields)

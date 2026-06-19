"""
PAN Card Information Extractor
"""
import re
from typing import Dict
import logging
from extractors.base_extractor import BaseExtractor

logger = logging.getLogger(__name__)


class PANExtractor(BaseExtractor):
    """
    Extracts information from PAN cards
    """
    
    def __init__(self):
        super().__init__()
        self.required_fields = ['pan_number', 'name']
    
    def extract(self, text: str) -> Dict:
        """
        Extract PAN card information from text
        
        Args:
            text: Extracted text from PAN card
            
        Returns:
            Dictionary with extracted PAN card fields
        """
        extracted = {
            'pan_number': self._extract_pan_number(text),
            'name': self._extract_name(text),
            'father_name': self._extract_father_name(text),
            'date_of_birth': self._extract_dob(text)
        }
        
        # Calculate confidence
        confidence = self.calculate_confidence(extracted, self.required_fields)
        extracted['extraction_confidence'] = confidence
        
        logger.info(f"PAN card extraction completed with confidence: {confidence:.2f}")
        return extracted
    
    def _extract_pan_number(self, text: str) -> str:
        """Extract PAN number"""
        # PAN format: AAAAA9999A
        pan_pattern = r'[A-Z]{5}[0-9]{4}[A-Z]{1}'
        
        matches = re.findall(pan_pattern, text.upper())
        
        # Filter out false positives
        for match in matches:
            # PAN shouldn't be all same letters or numbers
            if len(set(match)) > 3:
                return match
        
        return matches[0] if matches else ""
    
    def _extract_name(self, text: str) -> str:
        """Extract cardholder name"""
        labels = ['name', 'permanent account number', 'card holder']
        
        # Try finding after label
        name = self.find_field_value(text, labels)
        
        if not name or 'department' in name.lower() or 'income tax' in name.lower():
            # Look for name in typical position
            lines = [line.strip() for line in text.split('\n') if line.strip()]
            
            # Name is usually after "Permanent Account Number" or "Income Tax Department"
            for i, line in enumerate(lines):
                if any(kw in line.lower() for kw in ['permanent account number', 'income tax department']):
                    # Skip potentially noise lines and find next valid name
                    for j in range(i + 1, min(i + 4, len(lines))):
                        potential_name = lines[j]
                        # PAN Card names are usually uppercase
                        if self._is_valid_name(potential_name) and not any(x in potential_name.lower() for x in ['govt', 'india', 'number', 'income']):
                            return potential_name
                
                if 'father' in line.lower() and i > 0:
                    # Name usually immediately precedes Father's name
                    potential_name = lines[i - 1]
                    if self._is_valid_name(potential_name):
                        return potential_name
        
        return name if name else ""
    
    def _extract_father_name(self, text: str) -> str:
        """Extract father's name"""
        labels = ["father's name", "father name", "father", "son of"]
        
        father_name = self.find_field_value(text, labels)
        
        if not father_name:
            lines = [line.strip() for line in text.split('\n') if line.strip()]
            for i, line in enumerate(lines):
                if 'father' in line.lower() and i + 1 < len(lines):
                    potential = lines[i+1]
                    if self._is_valid_name(potential):
                        return potential
        
        return father_name if father_name else ""
    
    def _extract_dob(self, text: str) -> str:
        """Extract date of birth"""
        labels = ['date of birth', 'dob', 'birth date', 'born']
        
        dob = self.find_field_value(text, labels)
        
        # Look for dates
        dates = self.extract_dates(text)
        if dates:
            # If we found a label match and it's in dates, great
            if dob and dob in dates:
                return dob
            
            # Find the most plausible DOB date
            for date in dates:
                if self._is_valid_dob(date):
                    return date
        
        return dob if dob else ""
    
    def _is_valid_name(self, text: str) -> bool:
        """Check if text looks like a valid name"""
        if not text or len(text) < 3:
            return False
        
        # Should not contain specific PAN keywords
        noise = ['department', 'income', 'card', 'permanent', 'account', 'number', 'govt', 'india']
        if any(kw in text.lower() for kw in noise):
            return False
            
        # Should not be a PAN number itself
        if re.search(r'[A-Z]{5}[0-9]{4}[A-Z]{1}', text.upper()):
            return False

        # Should not contain numbers
        if re.search(r'\d', text):
            return False
        
        # Ratio of letters and spaces should be high
        alpha_ratio = sum(c.isalpha() or c.isspace() for c in text) / len(text)
        return alpha_ratio > 0.85
    
    def _is_valid_dob(self, date_str: str) -> bool:
        """Validate if date could be a date of birth"""
        # This is a simplified validation
        # In production, you'd parse and validate the actual date
        
        # Extract year if possible
        year_match = re.search(r'(19|20)\d{2}', date_str)
        if year_match:
            year = int(year_match.group(0))
            # DOB should be between 1920 and 2010 for most cases
            return 1920 <= year <= 2010
        
        return True  # If can't determine, accept it

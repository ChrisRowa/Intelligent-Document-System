# Extension Guide - Adding New Document Types

This guide explains how to extend the Document Understanding System to support new document categories (e.g., Bank Statements, Passport, Rent Agreements).

## 1. Define Keywords
Update `config.py` in the `DOCUMENT_KEYWORDS` section:
```python
DOCUMENT_KEYWORDS = {
    'Bank Statement': ['account balance', 'transaction date', 'opening balance'],
    # ...
}
```

## 2. Create an Extractor
Create a new file in `extractors/your_type_extractor.py`:
```python
from extractors.base_extractor import BaseExtractor

class YourTypeExtractor(BaseExtractor):
    def extract(self, text):
        data = super().extract(text) # Gets basic fields like date/amounts
        # Add your custom logic here
        return data
```

## 3. Register Extractor
Update `DocumentProcessor.__init__` in `main.py`:
```python
from extractors.your_type_extractor import YourTypeExtractor
...
self.extractors['Your Type'] = YourTypeExtractor()
```

## 4. Add Validation
Update `validator.py` with custom rules for your document type to ensure extraction quality.

## 5. Metadata Mapping
Update `csv_generator.py` to define which columns should appear in the CSV export for your new type.

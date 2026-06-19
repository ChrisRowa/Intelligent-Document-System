"""
Enhanced Classification Testing Script
Tests the improved classification system with accuracy reporting
"""
import os
import sys
from pathlib import Path
import json
from datetime import datetime
from typing import Dict

# Add project root to path
sys.path.append(str(Path(__file__).parent))

from classifier import DocumentClassifier
from enhanced_validator import EnhancedDataValidator
from extractors.bill_extractor import BillExtractor
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class EnhancedClassificationTester:
    """Test the enhanced classification system"""
    
    def __init__(self):
        self.classifier = DocumentClassifier()
        self.validator = EnhancedDataValidator()
        self.bill_extractor = BillExtractor()
        self.test_results = []
    
    def test_with_sample_texts(self):
        """Test classification with sample bill texts"""
        
        # Sample texts for different bill types
        sample_texts = {
            "Electricity Bill": """
            BESCOM Electricity Bill
            Consumer ID: 123456789
            Bill Number: EL/2024/001
            Bill Date: 15-03-2024
            Due Date: 30-03-2024
            Units Consumed: 250 kWh
            Current Charges: Rs. 1,250.00
            Previous Dues: Rs. 0.00
            Total Amount Due: Rs. 1,250.00
            """,
            
            "Water Bill": """
            Bangalore Water Supply
            Consumer Name: John Doe
            RR Number: BWSSB/456/789
            Bill Period: Mar 2024
            Bill Date: 10-03-2024
            Due Date: 25-03-2024
            Water Charges: Rs. 450.00
            Sewerage Charges: Rs. 200.00
            Total Amount: Rs. 650.00
            """,
            
            "Phone Bill": """
            Airtel Mobile Postpaid
            Customer Name: Jane Smith
            Mobile Number: 9876543210
            Bill Number: AIR/2024/03/001
            Bill Date: 05-03-2024
            Due Date: 20-03-2024
            Plan Charges: Rs. 299.00
            Data Usage: 15 GB
            Voice Calls: Unlimited
            Total Bill Amount: Rs. 599.00
            """,
            
            "Internet Bill": """
            JioFiber Broadband
            Customer ID: JIO/12345
            Service Address: 123 Main St, Bangalore
            Bill Date: 01-03-2024
            Due Date: 15-03-2024
            Plan: JioFiber 300 Mbps
            Monthly Rental: Rs. 699.00
            OTT Services: Rs. 199.00
            Total Amount: Rs. 898.00
            """,
            
            "Credit Card Bill": """
            HDFC Credit Card Statement
            Card Number: **** **** **** 1234
            Statement Date: 15-03-2024
            Payment Due Date: 30-03-2024
            Total Outstanding: Rs. 25,450.00
            Minimum Amount Due: Rs. 2,545.00
            Available Credit Limit: Rs. 74,550.00
            """,
            
            "Gas Bill": """
            Bharat Gas LPG Connection
            Consumer Name: Robert Johnson
            Consumer Number: BG/456/789
            Bill Date: 10-03-2024
            Delivery Date: 15-03-2024
            Cylinders: 2 x 14.2 kg
            Rate per Cylinder: Rs. 1,103.00
            Total Amount: Rs. 2,206.00
            """
        }
        
        logger.info("Starting enhanced classification tests...")
        
        for expected_type, text in sample_texts.items():
            result = self.test_single_document(text, expected_type)
            self.test_results.append(result)
            
            print(f"\n{'='*60}")
            print(f"Testing: {expected_type}")
            print(f"{'='*60}")
            print(f"Classified as: {result['classified_type']}")
            print(f"Confidence: {result['confidence']:.2%}")
            print(f"Match: {'YES' if result['is_correct'] else 'NO'}")
            print(f"Explanation: {result['explanation']}")
            
            if result['extraction_data']:
                print(f"\nExtracted Data:")
                for key, value in result['extraction_data'].items():
                    print(f"  {key}: {value}")
        
        self.generate_accuracy_report()
    
    def test_single_document(self, text: str, expected_type: str) -> Dict:
        """Test classification of a single document"""
        
        # Classification
        doc_type, confidence, details = self.classifier.classify(text)
        
        # Extraction if it's a bill
        extraction_data = {}
        if doc_type.startswith("Bill"):
            extraction_data = self.bill_extractor.extract(text)
        
        # Validation
        is_valid, errors, validation_details = self.validator.validate(doc_type, extraction_data)
        
        # Generate explanation
        explanation = self.classifier.get_classification_explanation(doc_type, confidence, details)
        
        return {
            'expected_type': expected_type,
            'classified_type': doc_type,
            'confidence': confidence,
            'is_correct': doc_type == expected_type,
            'explanation': explanation,
            'extraction_data': extraction_data,
            'validation_errors': errors,
            'validation_details': validation_details,
            'classification_details': details,
            'timestamp': datetime.now().isoformat()
        }
    
    def generate_accuracy_report(self):
        """Generate comprehensive accuracy report"""
        
        total_tests = len(self.test_results)
        correct_classifications = sum(1 for result in self.test_results if result['is_correct'])
        
        # Classification accuracy
        classification_accuracy = correct_classifications / total_tests if total_tests > 0 else 0
        
        # Confidence analysis
        high_confidence = sum(1 for result in self.test_results if result['confidence'] > 0.8)
        medium_confidence = sum(1 for result in self.test_results if 0.5 < result['confidence'] <= 0.8)
        low_confidence = sum(1 for result in self.test_results if result['confidence'] <= 0.5)
        
        # Type distribution
        type_distribution = {}
        for result in self.test_results:
            doc_type = result['classified_type']
            type_distribution[doc_type] = type_distribution.get(doc_type, 0) + 1
        
        # Validation success rate
        validation_success = sum(1 for result in self.test_results 
                               if len(result['validation_errors']) == 0)
        validation_accuracy = validation_success / total_tests if total_tests > 0 else 0
        
        # Get classifier and validator reports
        classifier_report = self.classifier.get_classification_accuracy_report()
        validator_report = self.validator.get_validation_report()
        
        print(f"\n{'='*80}")
        print("ENHANCED CLASSIFICATION ACCURACY REPORT")
        print(f"{'='*80}")
        print(f"Total Documents Tested: {total_tests}")
        print(f"Correct Classifications: {correct_classifications}")
        print(f"Classification Accuracy: {classification_accuracy:.2%}")
        print(f"Validation Success Rate: {validation_accuracy:.2%}")
        
        print(f"\nConfidence Distribution:")
        print(f"  High Confidence (>80%): {high_confidence} ({high_confidence/total_tests:.2%})")
        print(f"  Medium Confidence (50-80%): {medium_confidence} ({medium_confidence/total_tests:.2%})")
        print(f"  Low Confidence (<=50%): {low_confidence} ({low_confidence/total_tests:.2%})")
        
        print(f"\nDocument Type Distribution:")
        for doc_type, count in type_distribution.items():
            print(f"  {doc_type}: {count}")
        
        print(f"\nAnti-Hallucination Summary:")
        if 'anti_hallucination_summary' in validator_report:
            summary = validator_report['anti_hallucination_summary']
            print(f"  Empty Fields Detected: {summary['total_empty_fields_detected']}")
            print(f"  Suspicious Patterns: {summary['total_suspicious_patterns_detected']}")
            print(f"  Confidence Warnings: {summary['total_confidence_warnings']}")
            print(f"  Hallucination Risk Score: {summary['hallucination_risk_score']:.2f}")
        
        # Detailed results
        print(f"\nDetailed Test Results:")
        for i, result in enumerate(self.test_results, 1):
            status = "CORRECT" if result['is_correct'] else "INCORRECT"
            print(f"  {i}. {result['expected_type']} -> {result['classified_type']} ({status}) - {result['confidence']:.2%}")
        
        # Save detailed report
        report_data = {
            'test_summary': {
                'total_tests': total_tests,
                'correct_classifications': correct_classifications,
                'classification_accuracy': classification_accuracy,
                'validation_accuracy': validation_accuracy,
                'confidence_distribution': {
                    'high': high_confidence,
                    'medium': medium_confidence,
                    'low': low_confidence
                },
                'type_distribution': type_distribution
            },
            'classifier_report': classifier_report,
            'validator_report': validator_report,
            'detailed_results': self.test_results,
            'test_timestamp': datetime.now().isoformat()
        }
        
        report_file = Path('classification_accuracy_report.json')
        with open(report_file, 'w') as f:
            json.dump(report_data, f, indent=2)
        
        print(f"\nDetailed report saved to: {report_file}")
        
        return report_data
    
    def test_with_real_documents(self, input_dir: str = "input_documents"):
        """Test with real documents from input directory"""
        
        input_path = Path(input_dir)
        if not input_path.exists():
            logger.warning(f"Input directory {input_dir} does not exist")
            return
        
        # Get all image and PDF files
        document_files = []
        for ext in ['*.jpg', '*.jpeg', '*.png', '*.pdf', '*.tiff', '*.bmp']:
            document_files.extend(input_path.glob(ext))
        
        if not document_files:
            logger.warning(f"No documents found in {input_dir}")
            return
        
        logger.info(f"Found {len(document_files)} documents for testing")
        
        for doc_file in document_files[:5]:  # Test first 5 documents
            logger.info(f"Testing with {doc_file.name}")
            
            # Extract text (simplified for testing)
            try:
                # This would normally use OCR, but for testing we'll use filename
                text = f"Document: {doc_file.name}\n"
                text += "This is a test document for classification.\n"
                text += "Bill Number: TEST/2024/001\n"
                text += "Bill Date: 15-03-2024\n"
                text += "Total Amount: Rs. 1,000.00"
                
                result = self.test_single_document(text, "Unknown")
                self.test_results.append(result)
                
                print(f"\nTested: {doc_file.name}")
                print(f"Classified as: {result['classified_type']}")
                print(f"Confidence: {result['confidence']:.2%}")
                
            except Exception as e:
                logger.error(f"Error processing {doc_file}: {e}")


if __name__ == "__main__":
    tester = EnhancedClassificationTester()
    
    print("Enhanced Document Classification Testing")
    print("=" * 50)
    
    # Test with sample texts
    tester.test_with_sample_texts()
    
    # Optionally test with real documents
    print("\n" + "=" * 50)
    test_real = input("Test with real documents? (y/n): ").lower().strip()
    if test_real == 'y':
        tester.test_with_real_documents()
    
    print("\nTesting complete!")

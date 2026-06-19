"""
Enhanced Main Processing Script with Anti-Hallucination Features
Integrates all enhanced components for accurate document processing
"""
import os
import sys
from pathlib import Path
import json
import logging
from datetime import datetime
from typing import Dict, List, Tuple

# Add project root to path
sys.path.append(str(Path(__file__).parent))

from classifier import DocumentClassifier
from enhanced_validator import EnhancedDataValidator
from extractors.bill_extractor import BillExtractor
from extractors.invoice_extractor import InvoiceExtractor
from extractors.receipt_extractor import ReceiptExtractor
from extractors.pan_extractor import PANExtractor
from extractors.gst_extractor import GSTExtractor
from ocr_extractor import OCRExtractor
from csv_generator import CSVGenerator
from config import INPUT_DIR, OUTPUT_DIR, LOGS_DIR, CLASSIFICATION_CONFIDENCE_THRESHOLD

# Setup enhanced logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOGS_DIR / f"enhanced_processing_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class CustomJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        try:
            import numpy as np
            if isinstance(obj, np.bool_):
                return bool(obj)
            if isinstance(obj, np.integer):
                return int(obj)
            if isinstance(obj, np.floating):
                return float(obj)
            if isinstance(obj, np.ndarray):
                return obj.tolist()
        except ImportError:
            pass
        return super().default(obj)


class EnhancedDocumentProcessor:
    """Enhanced document processor with anti-hallucination measures"""
    
    def __init__(self):
        self.classifier = DocumentClassifier()
        self.validator = EnhancedDataValidator()
        self.ocr_extractor = OCRExtractor()
        self.csv_generator = CSVGenerator()
        
        # Initialize extractors
        self.extractors = {
            "Invoice": InvoiceExtractor(),
            "Bill": BillExtractor(),
            "Receipt": ReceiptExtractor(),
            "PAN Card": PANExtractor(),
            "GST Document": GSTExtractor()
        }
        
        self.processing_stats = {
            'total_processed': 0,
            'successful': 0,
            'failed': 0,
            'by_type': {},
            'accuracy_metrics': {},
            'anti_hallucination_stats': {}
        }
    
    def process_document(self, file_path: Path) -> Dict:
        """Process a single document with enhanced accuracy"""
        
        result = {
            'file_name': file_path.name,
            'file_path': str(file_path),
            'processing_timestamp': datetime.now().isoformat(),
            'status': 'processing',
            'errors': [],
            'warnings': []
        }
        
        try:
            # Step 1: OCR Extraction
            logger.info(f"Extracting text from {file_path.name}")
            ocr_result = self.ocr_extractor.extract_text(str(file_path))
            extracted_text = ocr_result.get('text', '')
            ocr_confidence = ocr_result.get('confidence', 0.0)
            
            if not extracted_text or len(extracted_text.strip()) < 10:
                result['status'] = 'failed'
                result['errors'].append("Insufficient text extracted from document")
                logger.warning(f"Insufficient text from {file_path.name}")
                return result
            
            result['extracted_text'] = extracted_text
            result['ocr_confidence'] = ocr_confidence
            
            # Step 2: Classification with enhanced accuracy
            logger.info(f"Classifying {file_path.name}")
            doc_type, classification_confidence, classification_details = self.classifier.classify(extracted_text)
            
            result['document_type'] = doc_type
            result['classification_confidence'] = classification_confidence
            result['classification_details'] = classification_details
            
            # Step 3: Information Extraction
            logger.info(f"Extracting information from {doc_type}")
            extractor = self.extractors.get(doc_type)
            extracted_data = {}
            
            if extractor:
                extracted_data = extractor.extract(extracted_text)
                result['extracted_data'] = extracted_data
                result['extraction_confidence'] = extracted_data.get('extraction_confidence', 0)
            else:
                result['extracted_data'] = {'error': f'No extractor available for {doc_type}'}
                result['extraction_confidence'] = 0
            
            # Step 4: Enhanced Validation
            logger.info(f"Validating extracted data for {doc_type}")
            is_valid, validation_errors, validation_details = self.validator.validate(doc_type, extracted_data)
            
            result['validation_status'] = 'valid' if is_valid else 'invalid'
            result['validation_errors'] = validation_errors
            result['validation_details'] = validation_details
            
            # Step 5: Anti-Hallucination Assessment
            hallucination_risk = self._assess_hallucination_risk(result)
            result['hallucination_risk'] = hallucination_risk
            
            # Step 6: Final Status Determination
            if is_valid and classification_confidence >= CLASSIFICATION_CONFIDENCE_THRESHOLD:
                result['status'] = 'successful'
                self.processing_stats['successful'] += 1
            else:
                result['status'] = 'needs_review'
                result['warnings'].append("Document needs manual review due to validation issues or low confidence")
            
            # Update statistics
            self.processing_stats['by_type'][doc_type] = self.processing_stats['by_type'].get(doc_type, 0) + 1
            
            logger.info(f"Processed {file_path.name}: {doc_type} (confidence: {classification_confidence:.2%})")
            
        except Exception as e:
            result['status'] = 'failed'
            result['errors'].append(f"Processing error: {str(e)}")
            self.processing_stats['failed'] += 1
            logger.error(f"Error processing {file_path.name}: {e}")
        
        self.processing_stats['total_processed'] += 1
        return result
    
    def _assess_hallucination_risk(self, result: Dict) -> Dict:
        """Assess risk of hallucination in processing results"""
        
        risk_factors = {
            'low_ocr_confidence': result.get('ocr_confidence', 0) < 0.5,
            'low_classification_confidence': result.get('classification_confidence', 0) < 0.5,
            'low_extraction_confidence': result.get('extraction_confidence', 0) < 0.5,
            'validation_errors': len(result.get('validation_errors', [])) > 0,
            'empty_extracted_fields': self._count_empty_fields(result.get('extracted_data', {})),
            'suspicious_patterns': self._detect_suspicious_patterns(result.get('extracted_data', {}))
        }
        
        # Calculate risk score
        risk_score = sum([
            risk_factors['low_ocr_confidence'] * 0.2,
            risk_factors['low_classification_confidence'] * 0.3,
            risk_factors['low_extraction_confidence'] * 0.2,
            risk_factors['validation_errors'] * 0.2,
            risk_factors['empty_extracted_fields'] * 0.05,
            risk_factors['suspicious_patterns'] * 0.05
        ])
        
        risk_level = 'low'
        if risk_score > 0.7:
            risk_level = 'high'
        elif risk_score > 0.4:
            risk_level = 'medium'
        
        return {
            'risk_factors': risk_factors,
            'risk_score': risk_score,
            'risk_level': risk_level,
            'recommendation': self._get_risk_recommendation(risk_level)
        }
    
    def _count_empty_fields(self, data: Dict) -> float:
        """Count percentage of empty fields"""
        if not data:
            return 1.0
        
        total_fields = len([k for k in data.keys() if not k.endswith('_confidence')])
        empty_fields = sum(1 for v in data.values() if not v or str(v).strip() in ['', 'N/A', 'NULL', 'None'])
        
        return empty_fields / total_fields if total_fields > 0 else 0
    
    def _detect_suspicious_patterns(self, data: Dict) -> bool:
        """Detect suspicious patterns in extracted data"""
        suspicious_count = 0
        
        for key, value in data.items():
            if isinstance(value, str):
                # Check for repeated characters
                if len(set(value)) < 3 and len(value) > 5:
                    suspicious_count += 1
                # Check for all caps short text
                elif value.isupper() and len(value) < 3:
                    suspicious_count += 1
                # Check for unusual spacing
                elif value.count(' ') > len(value.split()) * 0.8:
                    suspicious_count += 1
        
        return suspicious_count > 0
    
    def _get_risk_recommendation(self, risk_level: str) -> str:
        """Get recommendation based on risk level"""
        recommendations = {
            'low': "Processing appears reliable",
            'medium': "Manual review recommended for critical fields",
            'high': "Manual verification required - high hallucination risk"
        }
        return recommendations.get(risk_level, "Unknown risk level")
    
    def process_batch(self, input_directory: Path = None) -> Dict:
        """Process all documents in the input directory"""
        
        if input_directory is None:
            input_directory = INPUT_DIR
        
        if not input_directory.exists():
            logger.error(f"Input directory {input_directory} does not exist")
            return {'error': f'Input directory {input_directory} does not exist'}
        
        # Get all supported files
        supported_extensions = ['*.jpg', '*.jpeg', '*.png', '*.pdf', '*.tiff', '*.bmp']
        document_files = []
        
        for ext in supported_extensions:
            document_files.extend(input_directory.glob(ext))
        
        if not document_files:
            logger.warning(f"No documents found in {input_directory}")
            return {'message': 'No documents found for processing'}
        
        logger.info(f"Found {len(document_files)} documents to process")
        
        # Process each document
        results = []
        for file_path in document_files:
            logger.info(f"Processing {file_path.name}")
            result = self.process_document(file_path)
            results.append(result)
        
        # Generate comprehensive report
        processing_report = self._generate_processing_report(results)
        
        # Save results
        self._save_processing_results(results, processing_report)
        
        return processing_report
    
    def _generate_processing_report(self, results: List[Dict]) -> Dict:
        """Generate comprehensive processing report"""
        
        # Update accuracy metrics
        classifier_report = self.classifier.get_classification_accuracy_report()
        validator_report = self.validator.get_validation_report()
        
        # Calculate additional metrics
        high_confidence_docs = sum(1 for r in results if r.get('classification_confidence', 0) > 0.8)
        needs_review_docs = sum(1 for r in results if r.get('status') == 'needs_review')
        failed_docs = sum(1 for r in results if r.get('status') == 'failed')
        
        # Hallucination risk distribution
        risk_distribution = {'low': 0, 'medium': 0, 'high': 0}
        for result in results:
            risk_level = result.get('hallucination_risk', {}).get('risk_level', 'low')
            risk_distribution[risk_level] += 1
        
        self.processing_stats.update({
            'accuracy_metrics': classifier_report,
            'validation_metrics': validator_report,
            'confidence_distribution': {
                'high': high_confidence_docs,
                'medium': len(results) - high_confidence_docs - needs_review_docs - failed_docs,
                'low': needs_review_docs + failed_docs
            },
            'hallucination_risk_distribution': risk_distribution
        })
        
        return {
            'processing_summary': {
                'total_documents': len(results),
                'successful': self.processing_stats['successful'],
                'needs_review': needs_review_docs,
                'failed': failed_docs,
                'success_rate': self.processing_stats['successful'] / len(results) if results else 0
            },
            'document_type_distribution': self.processing_stats['by_type'],
            'accuracy_metrics': classifier_report,
            'validation_metrics': validator_report,
            'hallucination_analysis': {
                'risk_distribution': risk_distribution,
                'high_risk_percentage': risk_distribution['high'] / len(results) * 100 if results else 0,
                'recommendations': self._generate_batch_recommendations(results)
            },
            'detailed_results': results,
            'processing_timestamp': datetime.now().isoformat()
        }
    
    def _generate_batch_recommendations(self, results: List[Dict]) -> List[str]:
        """Generate recommendations based on batch processing results"""
        recommendations = []
        
        high_risk_count = sum(1 for r in results if r.get('hallucination_risk', {}).get('risk_level') == 'high')
        low_confidence_count = sum(1 for r in results if r.get('classification_confidence', 0) < 0.5)
        
        if high_risk_count > len(results) * 0.2:
            recommendations.append("High hallucination risk detected - consider improving image quality or OCR settings")
        
        if low_confidence_count > len(results) * 0.3:
            recommendations.append("Many documents have low confidence - review classification keywords and patterns")
        
        if sum(1 for r in results if r.get('status') == 'failed') > 0:
            recommendations.append("Some documents failed to process - check file formats and quality")
        
        if not recommendations:
            recommendations.append("Processing quality is good - no major issues detected")
        
        return recommendations
    
    def _save_processing_results(self, results: List[Dict], report: Dict):
        """Save processing results and reports"""
        
        # Save detailed results
        results_file = OUTPUT_DIR / f"enhanced_processing_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(results_file, 'w') as f:
            json.dump(report, f, indent=2, cls=CustomJSONEncoder)
        
        # Generate CSV reports
        csv_generator = CSVGenerator()
        
        # Separate results by document type
        by_type = {}
        for result in results:
            doc_type = result.get('document_type', 'Unknown')
            if doc_type not in by_type:
                by_type[doc_type] = []
            by_type[doc_type].append(result)
        
        # Generate CSV for each type
        for doc_type, type_results in by_type.items():
            if doc_type in self.extractors:
                csv_data = []
                for result in type_results:
                    extracted_data = result.get('extracted_data', {})
                    extracted_data.update({
                        'file_name': result['file_name'],
                        'document_type': result['document_type'],
                        'classification_confidence': result.get('classification_confidence', 0),
                        'validation_status': result.get('validation_status', 'unknown'),
                        'hallucination_risk': result.get('hallucination_risk', {}).get('risk_level', 'unknown')
                    })
                    csv_data.append(extracted_data)
                
                csv_generator.generate_csv(csv_data, doc_type)
        
        # Generate summary CSV
        summary_data = []
        for result in results:
            summary_data.append({
                'file_name': result['file_name'],
                'document_type': result.get('document_type', 'Unknown'),
                'classification_confidence': result.get('classification_confidence', 0),
                'validation_status': result.get('validation_status', 'unknown'),
                'hallucination_risk_level': result.get('hallucination_risk', {}).get('risk_level', 'unknown'),
                'processing_status': result.get('status', 'unknown'),
                'ocr_confidence': result.get('ocr_confidence', 0)
            })
        
        csv_generator.generate_summary_csv(summary_data)
        
        logger.info(f"Results saved to {results_file}")
        logger.info("CSV reports generated")


if __name__ == "__main__":
    processor = EnhancedDocumentProcessor()
    
    print("Enhanced Document Processing System")
    print("=" * 50)
    print("Features:")
    print("- Anti-hallucination detection")
    print("- Enhanced bill type classification")
    print("- Detailed accuracy reporting")
    print("- Comprehensive validation")
    print("=" * 50)
    
    # Process documents
    report = processor.process_batch()
    
    if 'error' in report:
        print(f"Error: {report['error']}")
    else:
        print(f"\nProcessing Complete!")
        print(f"Total Documents: {report['processing_summary']['total_documents']}")
        print(f"Successful: {report['processing_summary']['successful']}")
        print(f"Success Rate: {report['processing_summary']['success_rate']:.2%}")
        print(f"High Risk Documents: {report['hallucination_analysis']['risk_distribution']['high']}")
        
        print(f"\nRecommendations:")
        for rec in report['hallucination_analysis']['recommendations']:
            print(f"- {rec}")
    
    print("\nDetailed reports saved to output directory")

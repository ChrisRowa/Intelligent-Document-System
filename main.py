"""
Main Orchestration Script
Coordinates all modules to process financial documents
"""
import os
import sys
import shutil
import logging
import json
from pathlib import Path
from typing import Dict, List, Optional
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from tqdm import tqdm

try:
    import requests as _requests_lib
except ImportError:
    _requests_lib = None

from config import (
    INPUT_DIR, OUTPUT_DIR, LOGS_DIR, SEGREGATED_DIRS,
    LOG_FORMAT, LOG_LEVEL
)
from ocr_extractor import OCRExtractor
from classifier_ml import HybridDocumentClassifier as DocumentClassifier
from validator import DataValidator
from csv_generator import CSVGenerator
from settings_manager import settings_manager

# Import extractors
from extractors.invoice_extractor import InvoiceExtractor
from extractors.bill_extractor import BillExtractor
from extractors.receipt_extractor import ReceiptExtractor
from extractors.pan_extractor import PANExtractor
from extractors.gst_extractor import GSTExtractor

# Only configure file-level logging when run as __main__; otherwise let the
# caller (enhanced_app) control the root logger.
if __name__ == '__main__':
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL),
        format=LOG_FORMAT,
        handlers=[
            logging.FileHandler(LOGS_DIR / f"processing_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
            logging.StreamHandler(sys.stdout)
        ]
    )
logger = logging.getLogger(__name__)

# Global processor for workers
worker_processor = None

def init_worker(settings):
    """Initialize a DocumentProcessor once for each worker process"""
    global worker_processor
    from main import DocumentProcessor
    worker_processor = DocumentProcessor(settings=settings)

def _process_wrapper(file_path, settings):
    """Helper for ProcessPoolExecutor to process a document using the worker's persistent processor"""
    global worker_processor
    if worker_processor is None:
        from main import DocumentProcessor
        worker_processor = DocumentProcessor(settings=settings)
    return worker_processor.process_document(file_path)

class DocumentProcessor:
    """
    Main document processing pipeline
    """
    
    def __init__(self, settings: Dict = None):
        self.settings = settings or settings_manager.get_all()
        
        # Initialize components with settings
        self.ocr_extractor = OCRExtractor(self.settings)
        self.classifier = DocumentClassifier(self.settings)
        self.validator = DataValidator(self.settings)
        self.csv_generator = CSVGenerator(settings=self.settings)
        
        # Initialize extractors
        self.extractors = {
            'Invoice': InvoiceExtractor(),
            'Bill': BillExtractor(),
            'PAN Card': PANExtractor(),
            'GST Document': GSTExtractor()
        }
        # Bill sub-types all use the BillExtractor
        _bill_ext = self.extractors['Bill']
        for _sub in [
            'Electricity Bill', 'Water Bill', 'Gas Bill', 'Phone/Mobile Bill',
            'Internet Bill', 'Credit Card Bill', 'Insurance Bill',
            'Rent/Lease Bill', 'Subscription Bill', 'Utility Bill'
        ]:
            self.extractors[_sub] = _bill_ext
        
        logger.info(f"Document Processor initialized with settings: {list(self.settings.keys())}")
    
    def process_document(self, file_path: Path) -> Dict:
        """
        Process a single document
        
        Args:
            file_path: Path to document image
            
        Returns:
            Dictionary with processing results
        """
        logger.info(f"Processing: {file_path.name}")
        
        result = {
            'file_name': file_path.name,
            'file_path': str(file_path),
            'processing_status': 'Failed',
            'errors': []
        }
        
        try:
            # Step 1: Extract text using OCR
            logger.debug("Step 1: OCR extraction")
            ocr_result = self.ocr_extractor.extract_text(str(file_path))
            
            if ocr_result.get('error'):
                result['errors'].append(f"OCR Error: {ocr_result['error']}")
                return result
            
            extracted_text = ocr_result.get('text', '')
            if not extracted_text or len(extracted_text) < 10:
                result['errors'].append("Insufficient text extracted")
                result['document_type'] = 'Unknown'
                return result
            
            # Step 2: Classify document
            logger.debug("Step 2: Classification")
            doc_type, classification_conf, class_details = self.classifier.classify(extracted_text)
            
            result['document_type'] = doc_type
            result['classification_confidence'] = classification_conf
            result['classification_details'] = class_details
            
            if doc_type == 'Unknown':
                result['extracted_text_preview'] = extracted_text[:200]
                result['reason'] = class_details.get('reason', 'Could not classify')
                result['processing_status'] = 'Classified as Unknown'
                
                # Check for Premium AI Analysis mode
                if self.settings.get('ai_mode') == 'Premium':
                    logger.info("Triggering Premium AI Analysis for Unknown document...")
                    # This would call GPT-4o or Claude 3.5
                    result['processing_status'] = 'Pending AI Review'
                return result
            
            # Step 3: Information extraction for {doc_type}
            logger.debug(f"Step 3: Information extraction for {doc_type}")
            extractor = self.extractors.get(doc_type)
            
            # Fallback: bill sub-types use the Bill extractor
            if not extractor and doc_type.endswith('Bill'):
                extractor = self.extractors.get('Bill')
            
            if not extractor:
                result['errors'].append(f"No extractor available for {doc_type}")
                result['processing_status'] = 'Classified as Unknown'
                return result
            
            extracted_data = extractor.extract(extracted_text)
            result.update(extracted_data)
            
            # Step 4: Validate extracted data
            logger.debug("Step 4: Validation")
            is_valid, validation_errors = self.validator.validate(doc_type, extracted_data)
            
            result['validation_status'] = 'Valid' if is_valid else 'Invalid'
            result['validation_errors'] = validation_errors
            
            if validation_errors:
                result['errors'].extend(validation_errors)
            
            # Step 5: Segregate document
            logger.debug("Step 5: Segregation")
            segregated_path = self._segregate_document(file_path, doc_type)
            result['segregated_path'] = str(segregated_path) if segregated_path else ''
            
            result['processing_status'] = 'Success'
            logger.info(f"Successfully processed {file_path.name} as {doc_type}")
            
            # Step 6: Post-Processing Webhooks & Integrations
            if self.settings.get('webhook_url') and _requests_lib:
                try:
                    _requests_lib.post(self.settings['webhook_url'], json=result, timeout=5)
                    logger.info(f"Webhook sent successfully for {file_path.name}")
                except Exception as ex:
                    logger.warning(f"Webhook failed: {ex}")
                    
        except Exception as e:
            import traceback
            err_msg = f"{type(e).__name__}: {str(e)}"
            logger.error(f"Error processing {file_path.name}: {err_msg}", exc_info=True)
            result['errors'].append(f"Processing error: {err_msg}")
            result['debug_traceback'] = traceback.format_exc()[-500:]  # last 500 chars
        
        return result
    
    def process_batch(self, input_dir: Path = INPUT_DIR) -> Dict:
        """
        Process all documents in input directory
        
        Args:
            input_dir: Directory containing documents
            
        Returns:
            Dictionary with processing results
        """
        logger.info(f"Starting batch processing from: {input_dir}")
        
        # Get all image files
        image_extensions = ['.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.pdf']
        image_files = []
        
        for ext in image_extensions:
            image_files.extend(input_dir.glob(f'*{ext}'))
            image_files.extend(input_dir.glob(f'*{ext.upper()}'))
        
        if not image_files:
            logger.warning(f"No documents found in {input_dir}")
            return {
                'total_processed': 0,
                'successful': 0,
                'failed': 0,
                'documents': [],
                'documents_by_type': {k: 0 for k in ['Invoice', 'Bill', 'PAN Card', 'GST Document', 'Unknown']},
                'csv_files': {},
                'summary_csv': None,
                'excel_report': None,
                'cross_validation': {'duplicates': [], 'inconsistencies': [], 'warnings': []}
            }
        
        logger.info(f"Found {len(image_files)} documents to process")
        
        # Parallel processing for speed
        all_results = []
        documents_by_type = {k: [] for k in ['Invoice', 'Bill', 'PAN Card', 'GST Document', 'Unknown']}
        
        from concurrent.futures import ProcessPoolExecutor, as_completed
        max_workers = min(os.cpu_count() or 4, 12) # Scaled for high-performance
        
        logger.info(f"Starting parallel processing with {max_workers} processes")
        
        # Prepare settings for child processes
        current_settings = self.settings
        
        with ProcessPoolExecutor(
            max_workers=max_workers,
            initializer=init_worker,
            initargs=(current_settings,)
        ) as executor:
            # We use a helper function to avoid pickling self
            futures = {executor.submit(_process_wrapper, f, current_settings): f for f in image_files}
            
            for future in tqdm(as_completed(futures), total=len(image_files), desc="Processing (Parallel)"):
                try:
                    result = future.result()
                    all_results.append(result)
                    doc_type = result.get('document_type', 'Unknown')
                    # Bill sub-types (e.g., "Electricity Bill") bucket into "Bill" for CSV/reporting
                    bucket = doc_type if doc_type in documents_by_type else (
                        'Bill' if any(doc_type.endswith(suffix) for suffix in ['Bill', 'Receipt']) else 'Unknown'
                    )
                    if bucket not in documents_by_type:
                        documents_by_type[bucket] = []
                    documents_by_type[bucket].append(result)
                except Exception as e:
                    logger.error(f"Error in batch process: {e}")

        # Generate CSVs
        logger.info("Generating CSV reports")
        csv_files = self.csv_generator.generate_all_csvs(documents_by_type)
        
        # Generate summary CSV
        summary_csv = self.csv_generator.generate_summary_csv(all_results)
        
        # Generate Excel report
        try:
            excel_report = self.csv_generator.generate_excel_report(documents_by_type)
        except Exception as e:
            logger.warning(f"Could not generate Excel report: {str(e)}")
            excel_report = None
        
        # Cross-validate documents
        logger.info("Performing cross-validation")
        cross_validation = self.validator.cross_validate_documents(all_results)
        
        # Compile statistics
        successful = sum(1 for r in all_results if r.get('processing_status') == 'Success')
        failed = len(all_results) - successful
        
        results_summary = {
            'total_processed': len(all_results),
            'successful': successful,
            'failed': failed,
            'documents_by_type': {k: len(v) for k, v in documents_by_type.items()},
            'csv_files': csv_files,
            'summary_csv': summary_csv,
            'excel_report': excel_report,
            'cross_validation': cross_validation,
            'documents': all_results
        }
        
        # Print summary
        self._print_summary(results_summary)
        
        logger.info("Batch processing completed")
        return results_summary
    
    def _segregate_document(self, file_path: Path, doc_type: str) -> Path:
        """
        Copy document to type-specific folder
        
        Args:
            file_path: Original file path
            doc_type: Document type
            
        Returns:
            Path to segregated file
        """
        try:
            target_dir = SEGREGATED_DIRS.get(doc_type, SEGREGATED_DIRS['Unknown'])
            target_path = target_dir / file_path.name
            
            # Handle duplicate names
            counter = 1
            while target_path.exists():
                stem = file_path.stem
                suffix = file_path.suffix
                target_path = target_dir / f"{stem}_{counter}{suffix}"
                counter += 1
            
            shutil.copy2(file_path, target_path)
            logger.debug(f"Segregated to: {target_path}")
            return target_path
            
        except Exception as e:
            logger.error(f"Error segregating document: {str(e)}")
            return None
    
    def _print_summary(self, results: Dict):
        """Print processing summary"""
        print("\n" + "="*60)
        print("DOCUMENT PROCESSING SUMMARY")
        print("="*60)
        print(f"Total Documents Processed: {results['total_processed']}")
        print(f"Successful: {results['successful']}")
        print(f"Failed: {results['failed']}")
        print("\nDocuments by Type:")
        for doc_type, count in results['documents_by_type'].items():
            print(f"  {doc_type}: {count}")
        
        print("\nGenerated Files:")
        for doc_type, csv_file in results.get('csv_files', {}).items():
            print(f"  {doc_type}: {Path(csv_file).name}")
        
        if results.get('summary_csv'):
            print(f"\nSummary CSV: {Path(results['summary_csv']).name}")
        
        if results.get('excel_report'):
            print(f"Excel Report: {Path(results['excel_report']).name}")
        
        # Print validation warnings
        cross_val = results.get('cross_validation', {})
        if cross_val.get('duplicates'):
            print(f"\n[!] Warning: Found {len(cross_val['duplicates'])} duplicate documents")
            for dup in cross_val['duplicates'][:5]:  # Show first 5
                print(f"  - {dup['type']} #{dup['number']}: {dup['files']}")
        
        print("\nAll outputs saved to:", OUTPUT_DIR)
        print("="*60 + "\n")


def main():
    """Main entry point"""
    print("\n" + "="*60)
    print("INTELLIGENT DOCUMENT UNDERSTANDING SYSTEM")
    print("For Chartered Accountant Firms")
    print("="*60 + "\n")
    
    # Check if input directory has files
    if not INPUT_DIR.exists():
        print(f"Error: Input directory not found: {INPUT_DIR}")
        print(f"Please create it and place your documents there.")
        return
    
    # Count files
    image_extensions = ['.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.pdf']
    file_count = sum(len(list(INPUT_DIR.glob(f'*{ext}'))) for ext in image_extensions)
    
    if file_count == 0:
        print(f"No documents found in {INPUT_DIR}")
        print(f"Supported formats: {', '.join(image_extensions)}")
        print("\nPlease place your documents in the input_documents folder and run again.")
        return
    
    print(f"Found {file_count} documents to process\n")
    
    # Initialize processor
    try:
        processor = DocumentProcessor()
    except Exception as e:
        print(f"Error initializing processor: {str(e)}")
        logger.error(f"Initialization error: {str(e)}", exc_info=True)
        return
    
    # Process documents
    try:
        results = processor.process_batch()
        
        # Save detailed results to JSON (optional)
        import json
        results_file = OUTPUT_DIR / f"processing_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        # Remove non-serializable fields
        serializable_results = {
            'total_processed': results['total_processed'],
            'successful': results['successful'],
            'failed': results['failed'],
            'documents_by_type': results['documents_by_type'],
            'csv_files': results['csv_files'],
            'summary_csv': results['summary_csv'],
            'cross_validation': results['cross_validation']
        }
        
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump(serializable_results, f, indent=2, ensure_ascii=False)
        
        print(f"\nDetailed results saved to: {results_file.name}")
        
    except Exception as e:
        print(f"\nError during processing: {str(e)}")
        logger.error(f"Processing error: {str(e)}", exc_info=True)
        return
    
    print("\nProcessing complete! Check the output folder for results.")


if __name__ == "__main__":
    main()

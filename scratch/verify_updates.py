
import json
import os
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from settings_manager import settings_manager
from main import DocumentProcessor

def test_settings_persistence():
    print("Testing settings persistence...")
    initial_settings = settings_manager.get_all()
    print(f"Initial: {initial_settings['confidence_threshold']}%")
    
    # Update
    settings_manager.save_settings({"confidence_threshold": 85})
    updated = settings_manager.load_settings()
    print(f"Updated: {updated['confidence_threshold']}%")
    
    # Restore
    settings_manager.save_settings({"confidence_threshold": initial_settings['confidence_threshold']})
    print("Settings restored.\n")

def test_processor_init():
    print("Testing processor initialization...")
    processor = DocumentProcessor()
    print(f"Processor Threshold: {processor.classifier.confidence_threshold:.2f}")
    
    # Override
    custom_processor = DocumentProcessor(settings={"confidence_threshold": 95})
    print(f"Custom Processor Threshold: {custom_processor.classifier.confidence_threshold:.2f}")

if __name__ == "__main__":
    try:
        test_settings_persistence()
        test_processor_init()
        print("\nVerification Successful!")
    except Exception as e:
        print(f"\nVerification Failed: {e}")
        sys.exit(1)

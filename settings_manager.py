"""
Settings Manager Module
Handles persistence and retrieval of system configurations
"""
import json
import logging
from pathlib import Path
from typing import Any, Dict

import config

logger = logging.getLogger(__name__)

SETTINGS_FILE = Path(__file__).parent / "settings.json"

DEFAULT_SETTINGS = {
    "ocr_mode": getattr(config, "OCR_ENGINE", "hybrid"),
    "confidence_threshold": int(getattr(config, "CLASSIFICATION_CONFIDENCE_THRESHOLD", 0.6) * 100),
    "auto_correction": True,
    "export_location": str(getattr(config, "OUTPUT_DIR", "output")),
    "secure_encryption": False,
    "auto_cleanup": True,
    "parallel_workers": getattr(config, "PARALLEL_WORKERS", 8), # Increased for speed
    "gpu_acceleration": getattr(config, "GPU_ACCELERATION", True), # Enabled by default for speed
    "high_speed_mode": True, # New flag for high-speed processing
    "classification_logic": "Hybrid Engine", # Hybrid is generally faster/reliable than deep learning only
    "retention_period": 30, # days
    "cloud_sync": False,
    "output_format": "CSV + Excel"
}

class SettingsManager:
    def __init__(self):
        self.settings = self.load_settings()

    def load_settings(self) -> Dict[str, Any]:
        """Load settings from JSON file or use defaults"""
        if SETTINGS_FILE.exists():
            try:
                with open(SETTINGS_FILE, "r") as f:
                    saved_settings = json.load(f)
                    # Merge with defaults in case new settings were added
                    return {**DEFAULT_SETTINGS, **saved_settings}
            except Exception as e:
                logger.error(f"Error loading settings: {e}")
        
        return DEFAULT_SETTINGS.copy()

    def save_settings(self, new_settings: Dict[str, Any]) -> bool:
        """Save settings to JSON file"""
        try:
            # Update current settings
            self.settings.update(new_settings)
            with open(SETTINGS_FILE, "w") as f:
                json.dump(self.settings, f, indent=4)
            return True
        except Exception as e:
            logger.error(f"Error saving settings: {e}")
            return False

    def get(self, key: str, default: Any = None) -> Any:
        """Get a setting by key"""
        return self.settings.get(key, default)

    def get_all(self) -> Dict[str, Any]:
        """Return all current settings"""
        return self.settings

# Global instance
settings_manager = SettingsManager()

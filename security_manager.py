"""
Security Manager Module
Handles AES-256 encryption for sensitive document results
"""
import os
import base64
import logging
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

logger = logging.getLogger(__name__)

class SecurityManager:
    def __init__(self, password: str = "ipcv-secure-default-key-2024"):
        self.key = self._generate_key(password)
        self.fernet = Fernet(self.key)

    def _generate_key(self, password: str) -> bytes:
        """Derive a consistent key from a password"""
        salt = b'ipcv_salt_2024' # Fixed salt for consistency across restarts
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        return base64.urlsafe_b64encode(kdf.derive(password.encode()))

    def encrypt_file(self, file_path: Path) -> Path:
        """Encrypt a file and save with .encrypted suffix"""
        try:
            if not file_path.exists():
                return None
                
            with open(file_path, 'rb') as f:
                data = f.read()
                
            encrypted_data = self.fernet.encrypt(data)
            
            encrypted_path = file_path.with_suffix(file_path.suffix + '.encrypted')
            with open(encrypted_path, 'wb') as f:
                f.write(encrypted_data)
                
            logger.info(f"File encrypted successfully: {encrypted_path.name}")
            return encrypted_path
        except Exception as e:
            logger.error(f"Encryption failed: {e}")
            return None

    def decrypt_file(self, encrypted_path: Path) -> Path:
        """Decrypt a file and return the original path"""
        try:
            with open(encrypted_path, 'rb') as f:
                encrypted_data = f.read()
                
            decrypted_data = self.fernet.decrypt(encrypted_data)
            
            decrypted_path = Path(str(encrypted_path).replace('.encrypted', ''))
            with open(decrypted_path, 'wb') as f:
                f.write(decrypted_data)
                
            return decrypted_path
        except Exception as e:
            logger.error(f"Decryption failed: {e}")
            return None

# Global instance
security_manager = SecurityManager()

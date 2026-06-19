"""
Main Entry Point for IPCV Enhanced System
Launches the Flask + SocketIO + Dash application
"""
import os
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent))

from config import INPUT_DIR, OUTPUT_DIR, LOGS_DIR, WEB_HOST, WEB_PORT
from enhanced_app import app, socketio

def initialize_directories():
    """Ensure all required directories exist"""
    dirs = [
        INPUT_DIR,
        OUTPUT_DIR,
        LOGS_DIR,
        Path('static/css'),
        Path('static/js'),
        Path('static/images'),
        Path('templates/components')
    ]
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
        print(f"Directory verified: {d}")

import webbrowser
import threading
import time

def open_browser():
    """Wait briefly and open the web browser"""
    time.sleep(1.5)
    host = '127.0.0.1' if WEB_HOST == '0.0.0.0' else WEB_HOST
    url = f"http://{host}:{WEB_PORT}"
    print(f"\nOpening browser to {url} ...")
    webbrowser.open(url)

if __name__ == '__main__':
    print("\n" + "="*50)
    print("IPCV ENHANCED DOCUMENT PROCESSING SYSTEM")
    print("="*50)
    
    initialize_directories()
    
    print(f"\nSystem Status:")
    print(f" - Web Interface: http://{WEB_HOST}:{WEB_PORT}")
    print(f" - Analytics Dashboard: http://{WEB_HOST}:{WEB_PORT}/dashboard/")
    print(f" - Real-time Logs: Enabled")
    print(f" - OCR Engine: Hybrid (Tesseract + EasyOCR)")
    print(f"\nPress Ctrl+C to stop the server\n")
    
    try:
        threading.Thread(target=open_browser, daemon=True).start()
        socketio.run(app, host=WEB_HOST, port=WEB_PORT, debug=True, allow_unsafe_werkzeug=True)
    except KeyboardInterrupt:
        print("\n👋 System stopped by user.")

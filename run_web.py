#!/usr/bin/env python3
"""
Web Server Startup Script for Document Understanding System
"""

import os
import sys
import webbrowser
import threading
import time
from pathlib import Path


def open_browser():
    """Open browser after server starts"""
    time.sleep(3)
    webbrowser.open('http://localhost:5000')


def main():
    """Main entry point"""
    project_root = Path(__file__).parent.absolute()
    os.chdir(project_root)

    # Add project root to path
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    print("=" * 55)
    print("  IPCV - Intelligent Document Processing System")
    print("=" * 55)
    print(f"\n  Project Root : {project_root}")
    print(f"  Server URL   : http://localhost:5000")
    print("\n  Loading application modules...")

    try:
        from enhanced_app import app, socketio
        print("  [OK] Flask application loaded successfully")
    except Exception as e:
        print(f"\n  [ERROR] Failed to load application: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    # Ensure required directories exist
    for directory in ['input_documents', 'output', 'logs']:
        (project_root / directory).mkdir(exist_ok=True)

    print("\n  Starting server... (Press Ctrl+C to stop)\n")

    # Open browser in background
    threading.Thread(target=open_browser, daemon=True).start()

    try:
        socketio.run(
            app,
            host='0.0.0.0',
            port=5000,
            debug=False,
            allow_unsafe_werkzeug=True,
            use_reloader=False
        )
    except KeyboardInterrupt:
        print("\n\n  [OK] Server stopped gracefully.")
        sys.exit(0)
    except Exception as e:
        print(f"\n  [ERROR] Server crashed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()

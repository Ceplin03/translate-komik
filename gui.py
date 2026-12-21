#!/usr/bin/env python3
"""
API & Quota Health Monitor GUI Launcher
Auto Comic Translator
"""
import sys
import argparse
from pathlib import Path

# Add project root to path
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from gui_server import start_gui_server


def main():
    parser = argparse.ArgumentParser(description="API & Quota Health Monitor GUI")
    parser.add_argument("--port", "-p", type=int, default=5000, help="Port untuk GUI web (default: 5000)")
    parser.add_argument("--no-browser", action="store_true", help="Jangan buka browser otomatis")
    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("🎨 AUTO COMIC TRANSLATOR - API & USAGE CHECKER GUI")
    print("   Memeriksa koneksi Gemini API, DeepL, dan MyMemory")
    print("=" * 60)

    start_gui_server(port=args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    main()

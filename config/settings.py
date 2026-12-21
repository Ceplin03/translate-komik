import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# Directories
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
TEMP_DIR = BASE_DIR / "temp"
FONTS_DIR = BASE_DIR / "fonts"

INPUT_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
TEMP_DIR.mkdir(exist_ok=True)
FONTS_DIR.mkdir(exist_ok=True)

# API Settings
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# Default to gemini-3-flash-preview (fast, verified active, multimodal)
DEFAULT_MODEL = os.getenv("MODEL_NAME", "gemini-3-flash-preview")
TARGET_LANGUAGE = os.getenv("TARGET_LANG", "Indonesian")

# Translation Provider Options: "auto" (default with rollback), "gemini", "deepl", or "mymemory"
TRANSLATION_PROVIDER = os.getenv("TRANSLATION_PROVIDER", "auto").lower()
DEEPL_API_KEY = os.getenv("DEEPL_API_KEY", "")

# Smart Gutter Slicer Settings (optimized for Manhwa)
TARGET_SLICE_HEIGHT = 1800
MIN_SLICE_HEIGHT = 1000
MAX_SLICE_HEIGHT = 2400
GUTTER_VARIANCE_THRESHOLD = 5.0  # Rows with color variance below this are considered empty gutters

# Inpainting & Cleaning Settings
BUBBLE_PADDING = 3
INPAINT_RADIUS = 3

# Typesetting Settings
FONT_NAME = "comic.ttf"
FONT_PATH = FONTS_DIR / FONT_NAME
FALLBACK_FONT_SIZE = 24
MIN_FONT_SIZE = 12
MAX_FONT_SIZE = 52
DEFAULT_LINE_SPACING = 1.15
TEXT_COLOR = (0, 0, 0)  # Black by default

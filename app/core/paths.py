from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = APP_DIR / "static"
TEMPLATES_DIR = APP_DIR / "templates"
# Files that only local development writes.
LOCAL_IMAGES_DIR = APP_DIR.parent / "var" / "images"
LOCAL_IDS_DIR = APP_DIR.parent / "var" / "ids"

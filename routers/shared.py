"""Shared paths and web helpers used by the application and its routers."""

from pathlib import Path
from fastapi.templating import Jinja2Templates


BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")


def static_symbol_url(image_reference: str) -> str:
    """
    Return a cache-busted URL for an image stored under the static directory.

    Normalize path separators and remove any leading ``static/`` prefix before
    resolving the image beneath the project's static directory. The file's
    modification time is used as the cache version; missing files use version 0.
    """
    normalized = image_reference.replace("\\", "/").lstrip("/")
    normalized = normalized.removeprefix("static/")
    image_path = BASE_DIR / "static" / normalized
    version = image_path.stat().st_mtime_ns if image_path.is_file() else 0
    return f"/static/{normalized}?v={version}"
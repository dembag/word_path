"""Workflow for custom symbols owned by a user."""
from pathlib import Path
import uuid
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

import data_manager
import data_models as dm
from scripts.render_card import CardRenderer


class CustomSymbolBaseError(Exception):
    """Base exception for custom symbol creation failure."""


class CustomSymbolUserNotFoundError(CustomSymbolBaseError):
    """Raised when the user does not exist (404)."""


class CustomSymbolInvalidInputError(CustomSymbolBaseError):
    """Raised when word or page is not valid (422)."""


class CustomSymbolImageTooLargeError(CustomSymbolBaseError):
    """Raised when size or dimensions are too large (413)."""


class CustomSymbolUnsupportedImageError(CustomSymbolBaseError):
    """Raised when image is unsupported or corrupt (415)."""


def create_custom_symbol(
        db: Session,
        user_id: int,
        word: str,
        page: str,
        image_bytes: bytes,
        static_root: Path,
) -> dm.Symbol:
    """
    Create a learner-owned symbol and add it to the learner's vocabulary.

    Validate the request and image, render and save the symbol card, then persist
    the symbol and its vocabulary assignment. If persistence fails, roll back the
    database changes and remove the saved card.
    """
    user = db.get(dm.User, user_id)
    if user is None:
        raise CustomSymbolUserNotFoundError("User not found")
    word = word.strip()
    if not word or len(word) > 20:
        raise CustomSymbolInvalidInputError("Word label must be 1 to 20 characters.")
    if page not in {"personal", "core", "general"}:
        raise CustomSymbolInvalidInputError("Choose Personal, Core, or General.")

    if len(image_bytes) > 5 * 1024 * 1024:
        raise CustomSymbolImageTooLargeError("Image must be 5 MB or smaller.")
    try:
        with Image.open(BytesIO(image_bytes)) as source_image:
            if source_image.format not in {"PNG", "JPEG", "WEBP"}:
                raise CustomSymbolUnsupportedImageError("Upload a PNG, JPEG, or WebP image.")
            if source_image.width * source_image.height > 25_000_000:
                raise CustomSymbolImageTooLargeError("Image dimensions must be 25 megapixels or smaller.")
            source_image.verify()
        with Image.open(BytesIO(image_bytes)) as source_image:
            converted = ImageOps.exif_transpose(source_image)
            converted.thumbnail((1200, 1200))
            converted = converted.convert("RGBA" if "A" in converted.getbands() else "RGB")
            rendered_card = CardRenderer().render(converted, word)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        raise CustomSymbolUnsupportedImageError("The uploaded file is not a supported image.")

    image_directory = static_root / "custom_symbols" / str(user_id)
    image_directory.mkdir(parents=True, exist_ok=True)
    image_name = f"{uuid.uuid4().hex}_card.png"
    image_path = image_directory / image_name
    rendered_card.save(image_path, format="PNG")
    symbol = dm.Symbol(
        word=word,
        word_class="custom",
        image_reference=f"custom_symbols/{user_id}/{image_name}",
        source="custom_upload",
        owner_user_id=user_id,
    )
    try:
        db.add(symbol)
        db.flush()
        data_manager.update_user_vocabulary(db, user_id, symbol.symbol_id, page)
    except Exception:
        db.rollback()
        image_path.unlink(missing_ok=True)
        raise
    return symbol
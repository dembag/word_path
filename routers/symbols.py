"""API routes for shared and learner-owned symbols."""

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)

from sqlalchemy import select
from sqlalchemy.orm import Session

import data_models as dm
from api_schemas import SymbolResponse
from data_manager import get_db
from routers.shared import BASE_DIR
from services.symbols_custom import (
    create_custom_symbol,
    CustomSymbolUserNotFoundError,
    CustomSymbolUnsupportedImageError,
    CustomSymbolImageTooLargeError,
    CustomSymbolInvalidInputError,
)

router = APIRouter()


# ------ Symbols ------
@router.get("/symbols", response_model=list[SymbolResponse], status_code=status.HTTP_200_OK)
def display_symbols(
    db: Annotated[Session, Depends(get_db)],
    user_id: int | None = Query(default=None),
):
    """
    Handle the symbol collection endpoint.

    Builds the query used to collect symbols available to clients, including the
    shared symbol set and any applicable user-scoped symbol set. Results are ordered
    deterministically by word and symbol identifier so repeated requests produce a
    stable sequence.

    :param db: Database session dependency used to query users and symbols.
    :param user_id: Optional user identifier used to include user-owned symbols.
    :raises HTTPException: If ``user_id`` is provided and no matching user exists.
    :return: Symbols matching the requested visibility scope.
    :rtype: list[SymbolResponse]
    """
    statement = select(dm.Symbol).where(dm.Symbol.owner_user_id.is_(None))
    if user_id is not None:
        if db.get(dm.User, user_id) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        statement = select(dm.Symbol).where(
            (dm.Symbol.owner_user_id.is_(None)) | (dm.Symbol.owner_user_id == user_id)
        )
    return db.scalars(statement.order_by(dm.Symbol.word, dm.Symbol.symbol_id)).all()


@router.post("/symbols/custom", response_model=SymbolResponse, status_code=status.HTTP_201_CREATED)
def add_custom_symbol(
    user_id: int = Form(...),
    word: str = Form(...),
    page: str = Form(...),
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """
    Create a custom symbol from an uploaded image, render it as a symbol card, store
    the generated image, persist the symbol record, and add it to the selected user
    vocabulary page.

    :param user_id: Identifier of the user who owns the custom symbol.
    :param word: Label to display on the generated symbol card.
    :param page: Vocabulary page that should receive the new symbol.
    :param image: Uploaded image file used as the symbol artwork.
    :param db: Database session used to read, create, and update records.
    :return: Created custom symbol record.
    :raises HTTPException: If the user is not found, submitted data is invalid, the
        image is too large, or the uploaded file is not a supported image.
    """

    image_bytes = image.file.read()

    try:
        return create_custom_symbol(
            db,
            user_id,
            word,
            page,
            image_bytes,
            BASE_DIR / "static",
        )
    except CustomSymbolUserNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )
    except CustomSymbolInvalidInputError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        )
    except CustomSymbolImageTooLargeError as error:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(error),
        )
    except CustomSymbolUnsupportedImageError as error:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=str(error),
        )


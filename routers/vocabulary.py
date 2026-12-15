"""API routes for managing each learner's vocabulary."""

from typing import Annotated

from api_schemas import UserSymbolBase, UserSymbolResponse, VocabularyReorder
from data_manager import get_db
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from services.vocabulary import (
    add_symbol_to_vocabulary,
    get_user_vocabulary,
    remove_symbol_from_vocabulary as remove_vocabulary_assignment,
    reorder_user_vocabulary as reorder_vocabulary_service,
    VocabularyConflictError,
    VocabularyInvalidInputError,
    VocabularyNotFoundError,
)


router = APIRouter()


@router.get(
    "/vocabulary/{user_id}",
    response_model=list[UserSymbolResponse],
    status_code=status.HTTP_200_OK,
)
def display_user_vocabulary(user_id: int, db: Annotated[Session, Depends(get_db)]):
    """Return the vocabulary assigned to a learner."""
    try:
        return get_user_vocabulary(db, user_id)
    except VocabularyNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from None


@router.post("/vocabulary/{user_id}", response_model=UserSymbolBase)
def update_vocabulary(
    user_id: int,
    symbol_id: int,
    page: str,
    db: Annotated[Session, Depends(get_db)],
):
    """Add an available symbol to the learner's requested vocabulary page."""
    try:
        return add_symbol_to_vocabulary(db, user_id, symbol_id, page)
    except VocabularyNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from None
    except VocabularyInvalidInputError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from None
    except VocabularyConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from None


@router.put("/vocabulary/{user_id}/order", status_code=status.HTTP_204_NO_CONTENT)
def reorder_user_vocabulary(
    user_id: int,
    order: VocabularyReorder,
    db: Annotated[Session, Depends(get_db)],
):
    """Validate and save a learner's vocabulary order."""
    try:
        reorder_vocabulary_service(db, user_id, order.sections)
    except VocabularyNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from None
    except VocabularyInvalidInputError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from None


@router.delete(
    "/vocabulary/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_symbol_from_vocabulary(
    user_id: int,
    symbol_id: int,
    db: Annotated[Session, Depends(get_db)],
):
    """Remove a symbol assignment from a learner's vocabulary."""
    try:
        remove_vocabulary_assignment(db, user_id, symbol_id)
    except VocabularyNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from None

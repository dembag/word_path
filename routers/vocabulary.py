"""API routes for managing each learner's vocabulary."""

from typing import Annotated

import data_manager
import data_models as dm
from api_schemas import UserSymbolBase, UserSymbolResponse, VocabularyReorder
from data_manager import get_db
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session


router = APIRouter()


# ------ Vocabulary ------
@router.get(
    "/vocabulary/{user_id}",
    response_model=list[UserSymbolResponse],
    status_code=status.HTTP_200_OK,
)
def display_user_vocabulary(user_id: int, db: Annotated[Session, Depends(get_db)]):
    """
    Display the vocabulary associated with a user through the vocabulary endpoint.

    The function checks that the requested user exists and then retrieves the
    vocabulary entries available to that user from the database-backed data layer.

    :param user_id: Identifier of the user whose vocabulary is requested.
    :param db: Database session dependency used to access stored user and
        vocabulary data.
    :raises HTTPException: If no user exists for the supplied identifier.
    :return: Vocabulary entries available for the user.
    :rtype: list[UserSymbolResponse]
    """
    if db.get(dm.User, user_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    available_vocabulary = data_manager.get_user_vocabulary(db, user_id)
    return available_vocabulary


@router.post("/vocabulary/{user_id}", response_model=UserSymbolBase)
def update_vocabulary(
        user_id: int, symbol_id: int, page: str,
        db: Annotated[Session, Depends(get_db)]
):
    """
    Add an accessible symbol to a learner's vocabulary for the requested
    vocabulary page.

    The operation validates that the learner and symbol exist, that the requested
    page is supported, that the symbol is available to the learner, and that the
    symbol is not already present in the learner's vocabulary before persisting the
    update.

    :param user_id: Identifier of the learner whose vocabulary is being updated.
    :param symbol_id: Identifier of the symbol to add to the learner's vocabulary.
    :param page: Vocabulary page where the symbol should be added.
    :param db: Database session used to read and persist vocabulary data.
    :raises HTTPException: If the learner does not exist, the symbol does not
        exist, the page is unsupported, the symbol is unavailable to the learner,
        or the symbol is already in the learner's vocabulary.
    :return: Updated learner-symbol vocabulary association.
    :rtype: UserSymbolBase
    """
    if db.get(dm.User, user_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if db.get(dm.Symbol, symbol_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Symbol is not in the database",
        )

    if page not in {"personal", "core", "general"}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Choose Personal, Core, or General.")

    symbol = db.get(dm.Symbol, symbol_id)
    if symbol.owner_user_id is not None and symbol.owner_user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Symbol is not available to this learner")

    if db.get(dm.UserSymbol, (symbol_id, user_id)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Symbol is already in the vocabulary"
        )

    updated_symbol = data_manager.update_user_vocabulary(db, user_id, symbol_id, page)
    return updated_symbol


@router.put("/vocabulary/{user_id}/order", status_code=status.HTTP_204_NO_CONTENT)
def reorder_user_vocabulary(
    user_id: int,
    order: VocabularyReorder,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Reorders assigned vocabulary symbols by validating the submitted ordering and
    persisting updated section and position data.

    :param user_id: Identifier of the user whose vocabulary order is being updated.
    :param order: Submitted vocabulary section ordering to apply.
    :param db: Database session used to load and update user vocabulary records.
    :raises HTTPException: If the user does not exist.
    :raises HTTPException: If the submitted order does not include every assigned
        symbol exactly once.
    :return: None.
    :rtype: None
    """
    if db.get(dm.User, user_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    current = db.scalars(select(dm.UserSymbol).where(dm.UserSymbol.user_id == user_id)).all()
    submitted_ids = [symbol_id for ids in order.sections.values() for symbol_id in ids]
    if len(submitted_ids) != len(set(submitted_ids)) or set(submitted_ids) != {row.symbol_id for row in current}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Order must include every assigned symbol exactly once.")
    symbols_by_id = {row.symbol_id: row for row in current}
    for page in ("personal", "core", "general"):
        for position, symbol_id in enumerate(order.sections.get(page, []), start=1):
            symbols_by_id[symbol_id].page = page
            symbols_by_id[symbol_id].position = position
    db.commit()


@router.delete(
    "/vocabulary/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_symbol_from_vocabulary(
        user_id: int,
        symbol_id: int,
        db: Annotated[Session, Depends(get_db)],
):
    """
    Remove a symbol from a user's vocabulary.

    Validates that the requested user exists and that the specified symbol is
    currently associated with the user's vocabulary. If both records are found, the
    vocabulary entry is deleted and the change is committed to the database.

    :param user_id: Identifier of the user whose vocabulary entry should be
        removed.
    :param symbol_id: Identifier of the symbol to remove from the user's
        vocabulary.
    :param db: Database session used to retrieve, delete, and commit the
        vocabulary entry.
    :raises HTTPException: If the user does not exist or the symbol is not present
        in the user's vocabulary.
    :return: No content is returned after successful deletion.
    :rtype: None
    """
    user = db.get(dm.User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    word_to_remove = db.get(dm.UserSymbol, (symbol_id, user_id))
    if word_to_remove is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Word is not in the vocabulary"
        )

    # Delete profile
    db.delete(word_to_remove)
    db.commit()


"""Workflows for managing learner vocabulary assignments."""

from sqlalchemy import select
from sqlalchemy.orm import Session

import data_manager
import data_models as dm
from api_schemas import UserSymbolResponse


class VocabularyError(Exception):
    """Base error for learner vocabulary operations."""


class VocabularyNotFoundError(VocabularyError):
    """Base error for missing learners, symbols, or assignments."""


class VocabularyUserNotFoundError(VocabularyNotFoundError):
    """Raised when the requested learner does not exist."""


class VocabularySymbolNotFoundError(VocabularyNotFoundError):
    """Raised when the requested symbol does not exist."""


class VocabularyAssignmentNotFoundError(VocabularyNotFoundError):
    """Raised when the learner does not have the requested assignment."""


class VocabularySymbolUnavailableError(VocabularyNotFoundError):
    """Raised when a custom symbol belongs to another learner."""


class VocabularyInvalidInputError(VocabularyError):
    """Base error for invalid vocabulary requests."""


class VocabularyInvalidPageError(VocabularyInvalidInputError):
    """Raised when the requested vocabulary page is unsupported."""


class VocabularyInvalidOrderError(VocabularyInvalidInputError):
    """Raised when an order omits or repeats assigned symbols."""


class VocabularyConflictError(VocabularyError):
    """Base error for conflicting vocabulary operations."""


class VocabularySymbolAlreadyAssignedError(VocabularyConflictError):
    """Raised when the symbol is already assigned to the learner."""


def get_user_vocabulary(
    db: Session,
    user_id: int,
) -> list[UserSymbolResponse]:
    """Return a learner's vocabulary after confirming the learner exists."""
    if db.get(dm.User, user_id) is None:
        raise VocabularyUserNotFoundError("User not found")
    return data_manager.get_user_vocabulary(db, user_id)


def add_symbol_to_vocabulary(
    db: Session,
    user_id: int,
    symbol_id: int,
    page: str,
) -> dm.UserSymbol:
    """Validate and add an available symbol to a learner's vocabulary."""
    if db.get(dm.User, user_id) is None:
        raise VocabularyUserNotFoundError("User not found")

    symbol = db.get(dm.Symbol, symbol_id)
    if symbol is None:
        raise VocabularySymbolNotFoundError("Symbol is not in the database")

    if page not in {"personal", "core", "general"}:
        raise VocabularyInvalidPageError("Choose Personal, Core, or General.")

    if symbol.owner_user_id is not None and symbol.owner_user_id != user_id:
        raise VocabularySymbolUnavailableError(
            "Symbol is not available to this learner"
        )

    if db.get(dm.UserSymbol, (symbol_id, user_id)) is not None:
        raise VocabularySymbolAlreadyAssignedError(
            "Symbol is already in the vocabulary"
        )

    return data_manager.update_user_vocabulary(db, user_id, symbol_id, page)


def reorder_user_vocabulary(
    db: Session,
    user_id: int,
    sections: dict[str, list[int]],
) -> None:
    """Validate and persist a complete ordering of a learner's vocabulary."""
    if db.get(dm.User, user_id) is None:
        raise VocabularyUserNotFoundError("User not found")

    current = db.scalars(
        select(dm.UserSymbol).where(dm.UserSymbol.user_id == user_id)
    ).all()
    submitted_ids = [symbol_id for ids in sections.values() for symbol_id in ids]
    current_ids = {row.symbol_id for row in current}
    if (
        len(submitted_ids) != len(set(submitted_ids))
        or set(submitted_ids) != current_ids
    ):
        raise VocabularyInvalidOrderError(
            "Order must include every assigned symbol exactly once."
        )

    symbols_by_id = {row.symbol_id: row for row in current}
    for page in ("personal", "core", "general"):
        for position, symbol_id in enumerate(sections.get(page, []), start=1):
            symbols_by_id[symbol_id].page = page
            symbols_by_id[symbol_id].position = position
    db.commit()


def remove_symbol_from_vocabulary(
    db: Session,
    user_id: int,
    symbol_id: int,
) -> None:
    """Remove a symbol assignment after confirming the learner and assignment exist."""
    if db.get(dm.User, user_id) is None:
        raise VocabularyUserNotFoundError("User not found")

    association = db.get(dm.UserSymbol, (symbol_id, user_id))
    if association is None:
        raise VocabularyAssignmentNotFoundError(
            "Word is not in the vocabulary"
        )

    db.delete(association)
    db.commit()

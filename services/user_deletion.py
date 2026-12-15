"""The workflow for deleting a user profile and related symbols."""

from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

import data_models as dm

class DeleteUserError(Exception):
    """Base error for user deletion failure."""


class DeleteUserNotFoundError(DeleteUserError):
    """Raised when the requested user is not in the database."""


def delete_user_profile(
        db: Session,
        user_id: int,
        static_root: Path,
):
    """Deletes the requested user profile and related custom symbols."""

    user = db.get(dm.User, user_id)
    if user is None:
        raise DeleteUserNotFoundError("User not found")

    # Delete associated records
    db.execute(
        delete(dm.UserSymbol).where(dm.UserSymbol.user_id == user_id)
    )
    db.execute(
        delete(dm.PracticeSession).where(dm.PracticeSession.user_id == user_id)
    )
    custom_symbols = db.scalars(
        select(dm.Symbol).where(dm.Symbol.owner_user_id == user_id)
    ).all()
    for symbol in custom_symbols:
        image_path = static_root / symbol.image_reference
        image_path.unlink(missing_ok=True)
        db.delete(symbol)

    # Delete profile
    db.delete(user)
    db.commit()
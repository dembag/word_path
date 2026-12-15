"""Application workflow for updating a user profile."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from api_schemas import UserUpdate
import data_models as dm


class UserUpdateError(Exception):
    """Base exception for user update failure."""


class UserNotFoundError(UserUpdateError):
    """Raised if the user does not exist."""


class NullProfileFieldsError(UserUpdateError):
    """Raised when a provided profile field is Null."""


class UsernameAlreadyExistsError(UserUpdateError):
    """Raised if username already exists."""


def update_user_profile(
    db: Session,
    user_id: int,
    user_data: UserUpdate,
) -> dm.User:
    """Validate and update a user profile."""

    current_info = db.get(dm.User, user_id)
    if current_info is None:
        raise UserNotFoundError("User not found")

    # Drop unset fields
    update_data = user_data.model_dump(exclude_unset=True)
    if any(value is None for value in update_data.values()):
        raise NullProfileFieldsError("Profile fields cannot be null.")

    if "name" in update_data:
        duplicate = db.scalar(
            select(dm.User).where(
                dm.User.name == update_data["name"],
                dm.User.user_id != user_id,
            )
        )
        if duplicate:
            raise UsernameAlreadyExistsError("Username already exists.")

    for field, value in update_data.items():
        setattr(current_info, field, value)

    db.commit()
    db.refresh(current_info)
    return current_info

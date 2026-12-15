"""API routes for learner profile management."""

from typing import Annotated

import data_models as dm
from api_schemas import UserCreate, UserResponse, UserUpdate
from data_manager import get_db
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from routers.shared import BASE_DIR
from services.user_deletion import delete_user_profile, DeleteUserNotFoundError
from services.user_update import (
    update_user_profile,
    UserNotFoundError,
    UsernameAlreadyExistsError,
    NullProfileFieldsError,
)


router = APIRouter()


# ------ Users ------
@router.get(
    "/users",
    response_model=list[UserResponse],
    status_code=status.HTTP_200_OK,
)
def list_users(db: Annotated[Session, Depends(get_db)]):
    """
    Retrieve user records for the users endpoint.

    The endpoint queries persistent storage through the provided database session
    and delegates response serialization to the configured response model.

    :param db: Database session dependency used to execute the user selection query.
    :return: Collection of users retrieved from persistent storage.
    :rtype: list[UserResponse]
    """
    return db.scalars(select(dm.User)).all()


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user(user: UserCreate, db: Annotated[Session, Depends(get_db)]):
    """
    Create a user record after ensuring the requested username is available.

    The operation checks for an existing user with the same name, persists the
    validated user data, commits the transaction, and refreshes the stored record.

    :param user: User creation data containing the requested account details.
    :param db: Database session used to check uniqueness and persist the record.
    :raises HTTPException: If the requested username already exists.
    :return: The newly created user record after persistence and refresh.
    :rtype: dm.User
    """
    result = db.execute(
        select(dm.User).where(dm.User.name == user.name)
    )
    existing_user = result.scalars().first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists.",
        )

    new_user = dm.User(
        name=user.name,
        age_band=user.age_band,
        prompt_display=user.prompt_display,
        starting_format=user.starting_format,
        locations=user.locations,
        communication_goals=user.communication_goals,
        card_size=user.card_size,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return new_user


@router.get(
    "/users/{user_id}",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def get_user(
        user_id: int,
        db: Annotated[Session, Depends(get_db)],
):
    """
    Handle the user retrieval endpoint for the application API.

    The operation performs a database-backed lookup for a user resource and applies
    the endpoint's configured success and failure semantics through FastAPI
    response handling.

    :param user_id: Unique identifier used to locate the user.
    :param db: Database session dependency used to access persisted user records.
    :return: User record matching the requested identifier.
    :raises HTTPException: If the requested user cannot be found.
    """
    user = db.get(dm.User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user


@router.patch(
    "/users/{user_id}",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def user_update(
        user_id: int,
        user_data: UserUpdate,
        db: Annotated[Session, Depends(get_db)]
):
    """
    Update a user's profile and translate service errors into HTTP responses.

    The user-update service validates the supplied fields, checks username
    uniqueness, persists the changes, and returns the refreshed user.

    :param user_id: Identifier of the user to update.
    :param user_data: Partial profile data containing the requested changes.
    :param db: Database session passed to the user-update service.
    :raises HTTPException: If the user is missing, a supplied field is null,
        or the requested username is already in use.
    :return: The updated user record.
    """

    try:
        return update_user_profile(db, user_id, user_data)
    except UserNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )
    except UsernameAlreadyExistsError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )
    except NullProfileFieldsError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        )


@router.delete(
    "/users/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_user(
        user_id: int,
        db: Annotated[Session, Depends(get_db)],
):
    """
    Delete a user and remove records and files that depend on that user.

    Removes associated user-symbol links, practice sessions, custom symbols, and
    custom symbol image files before deleting the user record and committing the
    transaction.

    :param user_id: Identifier of the user to delete.
    :param db: Database session used to load, delete, and commit records.
    :raises HTTPException: Raised when the user does not exist.
    :return: No content is returned.
    :rtype: None
    """

    try:
        delete_user_profile(db, user_id, BASE_DIR / "static")
    except DeleteUserNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


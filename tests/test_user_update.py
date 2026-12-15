from types import SimpleNamespace

import pytest

import data_models as dm
import routers.users as users
from api_schemas import UserUpdate


class FakeDatabase:
    def __init__(self, user=None, duplicate_user=None):
        self.user = user
        self.duplicate_user = duplicate_user
        self.commit_count = 0
        self.refresh_count = 0

    def get(self, model, user_id):
        if model is dm.User and self.user is not None and user_id == self.user.user_id:
            return self.user
        return None

    def scalar(self, statement):
        return self.duplicate_user

    def commit(self):
        self.commit_count += 1

    def refresh(self, user):
        self.refresh_count += 1


def make_user():
    return SimpleNamespace(
        user_id=7,
        name="Mira",
        age_band="6-9",
        prompt_display="symbols_and_text",
        starting_format="choice",
        locations=["home"],
        communication_goals=["requesting"],
        card_size="medium",
    )


def test_update_missing_user_returns_not_found():
    db = FakeDatabase()

    with pytest.raises(users.HTTPException) as error:
        users.user_update(7, UserUpdate(name="Mira Updated"), db)

    assert error.value.status_code == 404
    assert error.value.detail == "User not found"
    assert db.commit_count == 0
    assert db.refresh_count == 0


def test_update_rejects_explicit_null_field():
    user = make_user()
    db = FakeDatabase(user)

    with pytest.raises(users.HTTPException) as error:
        users.user_update(7, UserUpdate(name=None), db)

    assert error.value.status_code == 422
    assert error.value.detail == "Profile fields cannot be null."
    assert user.name == "Mira"
    assert db.commit_count == 0


def test_update_rejects_duplicate_username():
    user = make_user()
    db = FakeDatabase(user, duplicate_user=SimpleNamespace(user_id=8))

    with pytest.raises(users.HTTPException) as error:
        users.user_update(7, UserUpdate(name="Another User"), db)

    assert error.value.status_code == 409
    assert error.value.detail == "Username already exists."
    assert user.name == "Mira"
    assert db.commit_count == 0


def test_partial_update_preserves_omitted_fields_and_persists():
    user = make_user()
    db = FakeDatabase(user)

    result = users.user_update(7, UserUpdate(locations=["home", "school"]), db)

    assert result is user
    assert user.locations == ["home", "school"]
    assert user.name == "Mira"
    assert user.age_band == "6-9"
    assert db.commit_count == 1
    assert db.refresh_count == 1

from types import SimpleNamespace

import data_models as dm
from fastapi import HTTPException, status
import pytest

import routers.vocabulary as vocabulary
import services.vocabulary as vocabulary_service
from routers.vocabulary import remove_symbol_from_vocabulary


class FakeDatabase:
    def __init__(self, user, association):
        self.user = user
        self.association = association
        self.get_calls = []
        self.deleted = []
        self.committed = False

    def get(self, model, key):
        self.get_calls.append((model, key))
        if model is dm.User:
            return self.user
        if model is dm.UserSymbol:
            return self.association
        raise AssertionError(f"Unexpected model lookup: {model}")

    def delete(self, record):
        self.deleted.append(record)

    def commit(self):
        self.committed = True


class FakeAddVocabularyDatabase:
    def __init__(self, user, symbol, association=None):
        self.user = user
        self.symbol = symbol
        self.association = association

    def get(self, model, key):
        if model is dm.User:
            return self.user
        if model is dm.Symbol:
            return self.symbol
        if model is dm.UserSymbol:
            assert key == (self.symbol.symbol_id, self.user.user_id)
            return self.association
        raise AssertionError(f"Unexpected model lookup: {model}")


def test_remove_symbol_uses_database_composite_key_order():
    user_id = 42
    symbol_id = 7
    user = object()
    association = object()
    db = FakeDatabase(user, association)

    remove_symbol_from_vocabulary(user_id, symbol_id, db)

    assert db.get_calls == [
        (dm.User, user_id),
        (dm.UserSymbol, (symbol_id, user_id)),
    ]
    assert db.deleted == [association]
    assert db.committed is True


def test_update_vocabulary_assigns_available_symbol_to_requested_page(monkeypatch):
    user_id = 42
    symbol_id = 7
    user = SimpleNamespace(user_id=user_id)
    symbol = SimpleNamespace(symbol_id=symbol_id, owner_user_id=None)
    association = object()
    db = FakeAddVocabularyDatabase(user, symbol)
    update_calls = []

    def update_user_vocabulary(db_arg, requested_user_id, requested_symbol_id, page):
        update_calls.append(
            (db_arg, requested_user_id, requested_symbol_id, page)
        )
        return association

    monkeypatch.setattr(
        vocabulary_service.data_manager,
        "update_user_vocabulary",
        update_user_vocabulary,
    )

    result = vocabulary.update_vocabulary(user_id, symbol_id, "core", db)

    assert result is association
    assert update_calls == [(db, user_id, symbol_id, "core")]


def test_update_vocabulary_rejects_duplicate_symbol_assignment():
    user_id = 42
    symbol_id = 7
    user = SimpleNamespace(user_id=user_id)
    symbol = SimpleNamespace(symbol_id=symbol_id, owner_user_id=None)
    existing_association = object()
    db = FakeAddVocabularyDatabase(user, symbol, existing_association)

    with pytest.raises(HTTPException) as error:
        vocabulary.update_vocabulary(user_id, symbol_id, "core", db)

    assert error.value.status_code == status.HTTP_409_CONFLICT
    assert error.value.detail == "Symbol is already in the vocabulary"


def test_update_vocabulary_rejects_missing_user():
    db = FakeAddVocabularyDatabase(None, None)

    with pytest.raises(HTTPException) as error:
        vocabulary.update_vocabulary(42, 7, "core", db)

    assert error.value.status_code == status.HTTP_404_NOT_FOUND
    assert error.value.detail == "User not found"


def test_update_vocabulary_rejects_missing_symbol():
    user = SimpleNamespace(user_id=42)
    db = FakeAddVocabularyDatabase(user, None)

    with pytest.raises(HTTPException) as error:
        vocabulary.update_vocabulary(42, 7, "core", db)

    assert error.value.status_code == status.HTTP_404_NOT_FOUND
    assert error.value.detail == "Symbol is not in the database"


def test_update_vocabulary_rejects_invalid_page():
    user = SimpleNamespace(user_id=42)
    symbol = SimpleNamespace(symbol_id=7, owner_user_id=None)
    db = FakeAddVocabularyDatabase(user, symbol)

    with pytest.raises(HTTPException) as error:
        vocabulary.update_vocabulary(42, 7, "unknown", db)

    assert error.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert error.value.detail == "Choose Personal, Core, or General."


def test_update_vocabulary_rejects_another_users_custom_symbol():
    user = SimpleNamespace(user_id=42)
    symbol = SimpleNamespace(symbol_id=7, owner_user_id=99)
    db = FakeAddVocabularyDatabase(user, symbol)

    with pytest.raises(HTTPException) as error:
        vocabulary.update_vocabulary(42, 7, "core", db)

    assert error.value.status_code == status.HTTP_404_NOT_FOUND
    assert error.value.detail == "Symbol is not available to this learner"


def test_display_user_vocabulary_returns_service_result(monkeypatch):
    user = SimpleNamespace(user_id=42)
    db = FakeAddVocabularyDatabase(user, None)
    expected_vocabulary = [object()]
    calls = []

    def get_user_vocabulary(db_arg, user_id):
        calls.append((db_arg, user_id))
        return expected_vocabulary

    monkeypatch.setattr(
        vocabulary_service.data_manager,
        "get_user_vocabulary",
        get_user_vocabulary,
    )

    result = vocabulary.display_user_vocabulary(42, db)

    assert result is expected_vocabulary
    assert calls == [(db, 42)]


def test_display_user_vocabulary_rejects_missing_user():
    db = FakeAddVocabularyDatabase(None, None)

    with pytest.raises(HTTPException) as error:
        vocabulary.display_user_vocabulary(42, db)

    assert error.value.status_code == status.HTTP_404_NOT_FOUND
    assert error.value.detail == "User not found"


class FakeReorderDatabase:
    def __init__(self, user, associations):
        self.user = user
        self.associations = associations
        self.committed = False

    def get(self, model, key):
        assert model is dm.User
        assert key == 42
        return self.user

    def scalars(self, statement):
        return SimpleNamespace(all=lambda: self.associations)

    def commit(self):
        self.committed = True


def test_reorder_user_vocabulary_updates_pages_and_positions():
    user = SimpleNamespace(user_id=42)
    first = SimpleNamespace(symbol_id=1, page="core", position=1)
    second = SimpleNamespace(symbol_id=2, page="core", position=2)
    db = FakeReorderDatabase(user, [first, second])
    order = SimpleNamespace(
        sections={"personal": [2], "core": [1], "general": []}
    )

    result = vocabulary.reorder_user_vocabulary(42, order, db)

    assert result is None
    assert (second.page, second.position) == ("personal", 1)
    assert (first.page, first.position) == ("core", 1)
    assert db.committed is True


def test_reorder_user_vocabulary_rejects_incomplete_order():
    user = SimpleNamespace(user_id=42)
    association = SimpleNamespace(symbol_id=1, page="core", position=1)
    db = FakeReorderDatabase(user, [association])
    order = SimpleNamespace(sections={"personal": [], "core": [], "general": []})

    with pytest.raises(HTTPException) as error:
        vocabulary.reorder_user_vocabulary(42, order, db)

    assert error.value.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert error.value.detail == "Order must include every assigned symbol exactly once."
    assert db.committed is False


def test_reorder_user_vocabulary_rejects_missing_user():
    db = FakeReorderDatabase(None, [])
    order = SimpleNamespace(sections={"personal": [], "core": [], "general": []})

    with pytest.raises(HTTPException) as error:
        vocabulary.reorder_user_vocabulary(42, order, db)

    assert error.value.status_code == status.HTTP_404_NOT_FOUND
    assert error.value.detail == "User not found"


def test_remove_symbol_rejects_missing_user():
    db = FakeDatabase(None, None)

    with pytest.raises(HTTPException) as error:
        remove_symbol_from_vocabulary(42, 7, db)

    assert error.value.status_code == status.HTTP_404_NOT_FOUND
    assert error.value.detail == "User not found"
    assert db.committed is False


def test_remove_symbol_rejects_missing_vocabulary_assignment():
    user_id = 42
    symbol_id = 7
    db = FakeDatabase(object(), None)

    with pytest.raises(HTTPException) as error:
        remove_symbol_from_vocabulary(user_id, symbol_id, db)

    assert error.value.status_code == status.HTTP_404_NOT_FOUND
    assert error.value.detail == "Word is not in the vocabulary"
    assert db.deleted == []
    assert db.committed is False

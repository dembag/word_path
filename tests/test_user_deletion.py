from types import SimpleNamespace

import pytest

import data_models as dm
import routers.users as users


class FakeScalarResult:
    def __init__(self, records):
        self.records = records

    def all(self):
        return self.records


class FakeDatabase:
    def __init__(self, user=None, custom_symbols=None):
        self.user = user
        self.custom_symbols = custom_symbols or []
        self.executed_statements = []
        self.scalar_statements = []
        self.deleted_records = []
        self.commit_count = 0

    def get(self, model, user_id):
        if model is dm.User and self.user is not None and user_id == self.user.user_id:
            return self.user
        return None

    def execute(self, statement):
        self.executed_statements.append(statement)

    def scalars(self, statement):
        self.scalar_statements.append(statement)
        return FakeScalarResult(self.custom_symbols)

    def delete(self, record):
        self.deleted_records.append(record)

    def commit(self):
        self.commit_count += 1


def test_delete_missing_user_returns_not_found_without_database_changes():
    db = FakeDatabase()

    with pytest.raises(users.HTTPException) as error:
        users.delete_user(7, db)

    assert error.value.status_code == 404
    assert error.value.detail == "User not found"
    assert db.executed_statements == []
    assert db.scalar_statements == []
    assert db.deleted_records == []
    assert db.commit_count == 0


def test_delete_user_removes_associations_symbols_and_custom_image(
    monkeypatch, tmp_path
):
    user = SimpleNamespace(user_id=7)
    image_reference = "custom_symbols/private.png"
    symbol_image = tmp_path / "static" / image_reference
    symbol_image.parent.mkdir(parents=True)
    symbol_image.write_bytes(b"image")
    symbol = SimpleNamespace(
        symbol_id=23,
        owner_user_id=user.user_id,
        image_reference=image_reference,
    )
    db = FakeDatabase(user, [symbol])
    monkeypatch.setattr(users, "BASE_DIR", tmp_path)

    result = users.delete_user(7, db)

    assert result is None
    assert not symbol_image.exists()
    assert [statement.table.name for statement in db.executed_statements] == [
        dm.UserSymbol.__tablename__,
        dm.PracticeSession.__tablename__,
    ]
    assert len(db.scalar_statements) == 1
    assert db.deleted_records == [symbol, user]
    assert db.commit_count == 1

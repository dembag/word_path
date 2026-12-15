import data_models as dm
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

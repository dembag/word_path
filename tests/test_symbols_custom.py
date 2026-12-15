from io import BytesIO
from types import SimpleNamespace

from PIL import Image
import pytest

import data_models as dm
import services.symbols_custom as custom_symbols


class FakeDatabase:
    def __init__(self, user):
        self.user = user
        self.added = []
        self.flushed = False
        self.rollback_count = 0

    def get(self, model, key):
        assert model is dm.User
        if self.user is None:
            assert key == 7
        else:
            assert key == self.user.user_id
        return self.user

    def add(self, record):
        self.added.append(record)

    def flush(self):
        self.flushed = True
        self.added[-1].symbol_id = 23

    def rollback(self):
        self.rollback_count += 1


class FakeCardRenderer:
    def render(self, image, word):
        assert word == "banana"
        return image.copy()


def make_user():
    return SimpleNamespace(user_id=7)


def make_png_bytes():
    image = Image.new("RGB", (2, 2), color="yellow")
    contents = BytesIO()
    image.save(contents, format="PNG")
    return contents.getvalue()


def test_create_custom_symbol_saves_card_and_assigns_vocabulary_page(
    monkeypatch,
    tmp_path,
):
    user = make_user()
    db = FakeDatabase(user)
    monkeypatch.setattr(custom_symbols, "CardRenderer", FakeCardRenderer)
    assignments = []

    def assign_symbol(db_arg, user_id, symbol_id, page):
        assignments.append((db_arg, user_id, symbol_id, page))

    monkeypatch.setattr(
        custom_symbols.data_manager,
        "update_user_vocabulary",
        assign_symbol,
    )

    symbol = custom_symbols.create_custom_symbol(
        db=db,
        user_id=user.user_id,
        word=" banana ",
        page="core",
        image_bytes=make_png_bytes(),
        static_root=tmp_path,
    )

    image_path = tmp_path / symbol.image_reference
    assert symbol.word == "banana"
    assert symbol.word_class == "custom"
    assert symbol.owner_user_id == user.user_id
    assert symbol.source == "custom_upload"
    assert symbol.image_reference.startswith("custom_symbols/7/")
    assert image_path.is_file()
    assert db.added == [symbol]
    assert db.flushed is True
    assert db.rollback_count == 0
    assert assignments == [(db, user.user_id, symbol.symbol_id, "core")]


def test_create_custom_symbol_rejects_missing_user(tmp_path):
    db = FakeDatabase(None)

    with pytest.raises(custom_symbols.CustomSymbolUserNotFoundError):
        custom_symbols.create_custom_symbol(
            db=db,
            user_id=7,
            word="banana",
            page="core",
            image_bytes=make_png_bytes(),
            static_root=tmp_path,
        )

    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("word", "page"),
    [
        ("   ", "core"),
        ("a" * 21, "core"),
        ("banana", "unknown"),
    ],
)
def test_create_custom_symbol_rejects_invalid_word_or_page(
    tmp_path,
    word,
    page,
):
    db = FakeDatabase(make_user())

    with pytest.raises(custom_symbols.CustomSymbolInvalidInputError):
        custom_symbols.create_custom_symbol(
            db=db,
            user_id=7,
            word=word,
            page=page,
            image_bytes=make_png_bytes(),
            static_root=tmp_path,
        )

    assert list(tmp_path.iterdir()) == []


def test_create_custom_symbol_rejects_oversized_upload(tmp_path):
    db = FakeDatabase(make_user())
    oversized_image = b"x" * (5 * 1024 * 1024 + 1)

    with pytest.raises(custom_symbols.CustomSymbolImageTooLargeError):
        custom_symbols.create_custom_symbol(
            db=db,
            user_id=7,
            word="banana",
            page="core",
            image_bytes=oversized_image,
            static_root=tmp_path,
        )

    assert list(tmp_path.iterdir()) == []


def test_create_custom_symbol_rejects_corrupt_image(tmp_path):
    db = FakeDatabase(make_user())

    with pytest.raises(custom_symbols.CustomSymbolUnsupportedImageError):
        custom_symbols.create_custom_symbol(
            db=db,
            user_id=7,
            word="banana",
            page="core",
            image_bytes=b"not an image",
            static_root=tmp_path,
        )

    assert list(tmp_path.iterdir()) == []


def test_create_custom_symbol_rolls_back_and_removes_card_if_assignment_fails(
    monkeypatch,
    tmp_path,
):
    user = make_user()
    db = FakeDatabase(user)
    monkeypatch.setattr(custom_symbols, "CardRenderer", FakeCardRenderer)

    def fail_assignment(*args):
        raise RuntimeError("assignment failed")

    monkeypatch.setattr(
        custom_symbols.data_manager,
        "update_user_vocabulary",
        fail_assignment,
    )

    with pytest.raises(RuntimeError, match="assignment failed"):
        custom_symbols.create_custom_symbol(
            db=db,
            user_id=user.user_id,
            word="banana",
            page="core",
            image_bytes=make_png_bytes(),
            static_root=tmp_path,
        )

    custom_symbol_dir = tmp_path / "custom_symbols" / str(user.user_id)
    assert custom_symbol_dir.is_dir()
    assert list(custom_symbol_dir.iterdir()) == []
    assert db.flushed is True
    assert db.rollback_count == 1

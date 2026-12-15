from io import BytesIO
from types import SimpleNamespace

from fastapi import HTTPException, status

import routers.symbols as symbols
from services.symbols_custom import (
    CustomSymbolImageTooLargeError,
    CustomSymbolInvalidInputError,
    CustomSymbolUnsupportedImageError,
    CustomSymbolUserNotFoundError,
)


def make_uploaded_file(contents=b"uploaded image bytes"):
    return SimpleNamespace(file=BytesIO(contents))


def test_add_custom_symbol_passes_upload_bytes_and_static_root(monkeypatch, tmp_path):
    uploaded_file = make_uploaded_file()
    db = object()
    expected_symbol = object()
    received = {}
    monkeypatch.setattr(symbols, "BASE_DIR", tmp_path)

    def fake_create_custom_symbol(*args):
        received["args"] = args
        return expected_symbol

    monkeypatch.setattr(symbols, "create_custom_symbol", fake_create_custom_symbol)

    result = symbols.add_custom_symbol(
        user_id=7,
        word="banana",
        page="core",
        image=uploaded_file,
        db=db,
    )

    assert result is expected_symbol
    assert received["args"] == (
        db,
        7,
        "banana",
        "core",
        b"uploaded image bytes",
        tmp_path / "static",
    )


def test_add_custom_symbol_maps_service_errors_to_http_statuses(monkeypatch, tmp_path):
    cases = [
        (CustomSymbolUserNotFoundError, status.HTTP_404_NOT_FOUND),
        (CustomSymbolInvalidInputError, status.HTTP_422_UNPROCESSABLE_CONTENT),
        (CustomSymbolImageTooLargeError, status.HTTP_413_CONTENT_TOO_LARGE),
        (CustomSymbolUnsupportedImageError, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE),
    ]
    monkeypatch.setattr(symbols, "BASE_DIR", tmp_path)

    for service_error, expected_status in cases:
        def fail(*args, error_type=service_error):
            raise error_type("test error")

        monkeypatch.setattr(symbols, "create_custom_symbol", fail)

        try:
            symbols.add_custom_symbol(
                user_id=7,
                word="banana",
                page="core",
                image=make_uploaded_file(),
                db=object(),
            )
        except HTTPException as error:
            assert error.status_code == expected_status
            assert error.detail == "test error"
        else:
            raise AssertionError(f"{service_error.__name__} was not translated to HTTPException")

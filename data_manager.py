""" Interactions with the database"""
import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, desc, select
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from typing import Literal

from api_schemas import UserSymbolResponse, NonBlankStr


load_dotenv(Path(__file__).resolve().with_name(".env"))

DATABASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(DATABASE_DIR, exist_ok=True)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{os.path.join(DATABASE_DIR, 'word_path.db')}",
)

# Create database connection
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30},
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass

import data_models as dm

# Generates sessions for routes
def get_db():
    with SessionLocal() as db:
        yield db


# ------ User Vocabulary ------
def get_user_vocabulary(db: Session, user_id: int) -> list[UserSymbolResponse]:
    """Gets a specific users' vocabulary."""

    rows = (
        db.execute(
            select(
                dm.UserSymbol.user_id,
                dm.UserSymbol.symbol_id,
                dm.UserSymbol.page,
                dm.UserSymbol.position,
                dm.Symbol.word,
                dm.Symbol.word_class,
            )
            .join(dm.Symbol, dm.UserSymbol.symbol_id == dm.Symbol.symbol_id)
            .where(dm.UserSymbol.user_id == user_id)
            .order_by(
                dm.UserSymbol.page,
                dm.UserSymbol.position,
                dm.UserSymbol.symbol_id,
            )
        )
        .mappings()
        .all()
    )

    return [UserSymbolResponse.model_validate(dict(row)) for row in rows]


def update_user_vocabulary(
    db: Session,
    user_id: int,
    symbol_id: int,
    page: str,
):
    """Adds a symbol to the user's vocabulary."""
    import data_models as dm

    # Find last position on selected page
    last_symbol = db.scalars(
        select(dm.UserSymbol)
        .where(dm.UserSymbol.user_id == user_id)
        .where(dm.UserSymbol.page == page)
        .order_by(desc(dm.UserSymbol.position))
    ).first()

    if last_symbol is None:
        position = 1
    else:
        position = last_symbol.position + 1

    added_symbol = dm.UserSymbol(
        user_id=user_id, symbol_id=symbol_id, page=page, position=position
    )
    db.add(added_symbol)
    db.commit()
    db.refresh(added_symbol)

    return added_symbol


def prompt_catalog(
    db: Session,
) -> list[dict[str, int | str]]:
    """Return each symbol's ID and word from the symbol catalog."""
    import data_models as dm

    rows = (
        db.execute(
            select(dm.Symbol.symbol_id, dm.Symbol.word, dm.Symbol.word_class).order_by(
                dm.Symbol.symbol_id
            )
        )
        .mappings()
        .all()
    )

    return [dict(row) for row in rows]


# Map the words to symbols from the question generator
def map_word_to_symbol(
    db: Session,
    word: NonBlankStr,
    source: Literal["question", "available_words"],
    available_ids: list[int] | None = None,
) -> int:
    """
    Resolve a vocabulary word to a unique symbol identifier using the selected lookup
    scope.

    The lookup is performed against the symbol table and must produce exactly one
    matching symbol. The selected scope determines whether the search is performed
    globally or limited to a provided set of eligible symbol identifiers.

    :param db: Database session used to execute the symbol lookup.
    :param word: Word value to resolve to a symbol identifier.
    :param source: Lookup scope that determines how matching symbols are searched.
    :param available_ids: Eligible symbol identifiers used when the lookup scope is
        limited to available words.
    :return: Unique symbol identifier matching the supplied lookup criteria.
    :raises ValueError: If the available symbol identifiers are required but not
        provided, if the lookup scope is unknown, if no matching symbol is found, or
        if more than one matching symbol is found.
    """
    if source == "question":
        statement = select(dm.Symbol.symbol_id).where(dm.Symbol.word == word)
    elif source == "available_words":
        if available_ids is None:
            raise ValueError("available_ids is required for learner vocabulary lookup")

        statement = select(dm.Symbol.symbol_id).where(
            dm.Symbol.word == word,
            dm.Symbol.symbol_id.in_(available_ids),
        )
    else:
        raise ValueError(f"Unknown symbol lookup source: {source}")

    symbol_ids = db.scalars(statement).all()

    if not symbol_ids:
        raise ValueError(f"No symbol found for {word}")
    if len(symbol_ids) > 1:
        raise ValueError(f"There is more than one entry for this word: {word}")

    return symbol_ids[0]
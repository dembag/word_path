"""HTML routes for profile pages and learner practice."""

import random
from typing import Annotated

import data_manager
import data_models as dm
from data_manager import get_db
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from routers.shared import static_symbol_url, templates
from sqlalchemy import select
from sqlalchemy.orm import Session

router = APIRouter()

# ------ Browser interface ------
@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def profile_splash(request: Request, db: Annotated[Session, Depends(get_db)]):
    """
    Render the profile selection splash page for the application.

    The page prepares the data needed by the home template so visitors can choose
    from available profiles. The route configuration excludes this endpoint from
    the generated API schema.

    :param request: Incoming HTTP request used by the template response.
    :param db: Database session dependency used to load profile records.
    :return: Template response for the profile selection page.
    """
    users = db.scalars(select(dm.User).order_by(dm.User.name)).all()
    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={"title": "Choose a profile", "users": users},
    )


@router.get("/profiles/new", response_class=HTMLResponse, include_in_schema=False)
def new_profile_page(request: Request):
    """
    Render the page used to create a new learner profile.

    Builds the template response for the profile creation form and supplies the
    template context required to populate page metadata and selectable form options,
    including age bands, response formats, prompt display modes, communication goals,
    and card sizes.

    :param request: Incoming HTTP request used by the template renderer to build the
        response context.
    :return: Rendered profile creation page response.
    :rtype: TemplateResponse
    """
    return templates.TemplateResponse(
        request=request,
        name="add_profile.html",
        context={
            "title": "Add a learner",
            "age_bands": ["0-5", "6-9", "10-13", "14-17", "18+"],
            "formats": ["choice", "sentence"],
            "prompt_displays": ["text_only", "symbols_and_text"],
            "communication_goals": [
                ("requesting", "Requesting"),
                ("sharing_information", "Sharing information"),
                ("social_interaction", "Social interaction"),
                ("communication_repair", "Communication repair"),
            ],
            "card_sizes": ["small", "medium", "large"],
        },
    )


@router.get("/profiles/{user_id}", response_class=HTMLResponse, include_in_schema=False)
def profile_pre_session(
    user_id: int,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Render the pre-session practice setup profile page.

    Builds the data needed by the pre-session template for a profile page and
    delegates rendering to the configured template engine. The response is intended
    for direct HTML delivery and is excluded from the generated API schema.

    :param user_id: Identifier of the profile owner whose practice setup page is
        requested.
    :param request: Incoming HTTP request associated with the page render.
    :param db: Database session used to load profile data.
    :raises HTTPException: If no user exists for the requested identifier.
    :return: Rendered pre-session profile page response.
    :rtype: TemplateResponse
    """
    user = db.get(dm.User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    goal_labels = {
        "requesting": "Requesting",
        "sharing_information": "Sharing information",
        "social_interaction": "Social interaction",
        "communication_repair": "Communication repair",
    }
    return templates.TemplateResponse(
        request=request,
        name="pre_session.html",
        context={
            "title": f"{user.name}'s practice setup",
            "user": user,
            "goal_labels": goal_labels,
        },
    )


@router.get(
    "/profiles/{user_id}/settings",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def profile_settings_page(
    user_id: int,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Render the settings page for a profile that exists in the database.

    The generated page is populated with the profile information and the
    available settings choices used by the template to display configurable
    communication, presentation, and card layout preferences.

    :param user_id: Identifier of the profile whose settings page is requested.
    :param request: Incoming web request used to build the template response.
    :param db: Database session used to load the profile.
    :raises HTTPException: If the requested profile cannot be found.
    :return: Template response containing the rendered profile settings page.
    :rtype: TemplateResponse
    """
    user = db.get(dm.User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return templates.TemplateResponse(
        request=request,
        name="profile_settings.html",
        context={
            "title": f"Settings for {user.name}",
            "user": user,
            "age_bands": ["0-5", "6-9", "10-13", "14-17", "18+"],
            "formats": ["choice", "sentence"],
            "prompt_displays": ["text_only", "symbols_and_text"],
            "communication_goals": [
                ("requesting", "Requesting"),
                ("sharing_information", "Sharing information"),
                ("social_interaction", "Social interaction"),
                ("communication_repair", "Communication repair"),
            ],
            "card_sizes": ["small", "medium", "large"],
        },
    )


@router.get("/profiles/{user_id}/vocabulary", response_class=HTMLResponse, include_in_schema=False)
def profile_vocabulary_page(
    user_id: int,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Render the vocabulary management page for a specific user.

    Loads the requested user, retrieves the user's vocabulary entries, resolves each
    entry to its symbol data, and prepares the template context used to display the
    vocabulary manager page. Each vocabulary item is enriched with display metadata,
    including its symbol image URL and whether the symbol belongs to the requested
    user.

    :param user_id: Identifier of the user whose vocabulary is displayed.
    :param request: Incoming request used to render the template response.
    :param db: Database session used to retrieve the user, vocabulary entries, and
        related symbols.
    :raises HTTPException: If the requested user cannot be found.
    :return: Template response for the vocabulary manager page.
    :rtype: TemplateResponse
    """
    user = db.get(dm.User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    vocabulary = data_manager.get_user_vocabulary(db, user_id)
    symbols = []
    for item in vocabulary:
        symbol = db.get(dm.Symbol, item.symbol_id)
        symbols.append({
            "symbol_id": item.symbol_id,
            "word": item.word,
            "word_class": item.word_class,
            "page": item.page,
            "position": item.position,
            "image_url": static_symbol_url(symbol.image_reference),
            "custom": symbol.owner_user_id == user_id,
        })
    return templates.TemplateResponse(
        request=request,
        name="vocabulary_manager.html",
        context={"title": f"Vocabulary for {user.name}", "user": user, "vocabulary": symbols},
    )


@router.get("/practice/{session_id}", response_class=HTMLResponse, include_in_schema=False)
def practice_page(
    session_id: int,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Render the learner practice interface by assembling the current practice
    session, resolving symbol data for questions, preparing vocabulary board
    pages, and building the template context used by the page.

    :param session_id: Identifier of the practice session to display.
    :param request: Incoming web request used to render the template response.
    :param db: Database session used to load practice, learner, symbol, and
        vocabulary records.
    :return: Rendered practice page template response.
    :rtype: TemplateResponse
    :raises HTTPException: If the practice session or learner profile cannot be
        found.
    """
    practice_session = db.get(dm.PracticeSession, session_id)
    if practice_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Practice session not found",
        )

    user = db.get(dm.User, practice_session.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learner profile not found",
        )

    questions = practice_session.scenario.get("questions", [])
    symbol_ids = {
        symbol_id
        for question in questions
        for symbol_id in (
            question.get("question_symbol_ids", [])
            + question.get("available_symbol_ids", [])
        )
    }
    symbols = db.scalars(
        select(dm.Symbol).where(dm.Symbol.symbol_id.in_(symbol_ids))
    ).all()
    symbols_by_id = {symbol.symbol_id: symbol for symbol in symbols}

    ui_questions = []
    for question in questions:
        ui_question = dict(question)
        ui_question["question_symbols"] = []
        for symbol_id in question.get("question_symbol_ids", []):
            symbol = symbols_by_id.get(symbol_id)
            if symbol is None:
                continue
            ui_question["question_symbols"].append(
                {
                    "symbol_id": symbol.symbol_id,
                    "word": symbol.word,
                    "image_url": static_symbol_url(symbol.image_reference),
                }
            )
        ui_question["available_symbols"] = []
        available_symbol_ids = question.get("available_symbol_ids", []).copy()
        random.shuffle(available_symbol_ids)

        for symbol_id in available_symbol_ids:
            symbol = symbols_by_id.get(symbol_id)
            if symbol is None:
                continue
            ui_question["available_symbols"].append(
                {
                    "symbol_id": symbol.symbol_id,
                    "word": symbol.word,
                    "image_url": static_symbol_url(symbol.image_reference),
                }
            )
        ui_questions.append(ui_question)

    vocabulary = data_manager.get_user_vocabulary(db, user.user_id)
    vocabulary_ids = [symbol.symbol_id for symbol in vocabulary]
    vocabulary_symbols = db.scalars(
        select(dm.Symbol).where(dm.Symbol.symbol_id.in_(vocabulary_ids))
    ).all()
    vocabulary_by_id = {symbol.symbol_id: symbol for symbol in vocabulary_symbols}

    board_symbols = {page: [] for page in ("personal", "core", "general")}
    for user_symbol in vocabulary:
        symbol = vocabulary_by_id.get(user_symbol.symbol_id)
        if symbol is None:
            continue
        if user_symbol.page in {"people", "personal"}:
            page = "personal"
        elif user_symbol.page == "core":
            page = "core"
        else:
            page = "general"
        board_symbol = {
            "symbol_id": symbol.symbol_id,
            "word": symbol.word,
            "word_class": symbol.word_class,
            "page": page,
            "position": user_symbol.position,
            "image_url": static_symbol_url(symbol.image_reference),
        }
        board_symbols[page].append(board_symbol)

    board_pages = [
        {
            "page": page,
            "symbols": sorted(
                symbols,
                key=lambda item: (item["position"], item["symbol_id"]),
            ),
        }
        for page, symbols in board_symbols.items()
        if symbols
    ]

    return templates.TemplateResponse(
        request=request,
        name="practice.html",
        context={
            "title": f"{user.name}'s practice session",
            "user": user,
            "practice_session": practice_session,
            "practice_questions": ui_questions,
            "board_pages": board_pages,
            "total_questions": len(ui_questions),
        },
    )
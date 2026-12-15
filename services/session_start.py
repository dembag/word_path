"""Application workflow for starting learner practice sessions."""

import random
import uuid
from typing import Any

import ai_service
import data_manager
import data_models as dm
from api_schemas import PracticeSessionQuestionBatch, StartPracticeSession
from sqlalchemy.orm import Session


class SessionStartError(Exception):
    """Base error for a practice-session start failure."""


class LearnerNotFoundError(SessionStartError):
    """Raised when the requested learner does not exist."""


class SessionConfigurationError(SessionStartError):
    """Raised when the learner's settings or vocabulary reject the request."""


class QuestionGenerationUnavailableError(SessionStartError):
    """Raised when practice questions cannot be generated."""


def create_practice_session(
    db: Session,
    request: StartPracticeSession,
) -> dict[str, Any]:
    """Validate the request, generate questions, and persist the new session."""

    user = db.get(dm.User, request.user_id)
    if user is None:
        raise LearnerNotFoundError("User not found")

    communication_goal = request.communication_goal
    practice_format = request.practice_format

    # Check the goal and format is enabled in user profile
    if communication_goal not in user.communication_goals:
        raise SessionConfigurationError("Requested communication goal is not enabled in user's profile")

    if practice_format != user.starting_format:
        raise SessionConfigurationError("Requested session format is not selected in user's profile")

    # Check if location is set, otherwise use random location or none
    if request.location is not None:
        if request.location not in user.locations:
            raise SessionConfigurationError("Requested location is not saved in user's profile")
        location = request.location
    elif user.locations:
        location = random.choice(user.locations)
    else:
        location = None

    # Get user's available vocabulary
    available_vocabulary = data_manager.get_user_vocabulary(
        db, request.user_id
    )

    if len(available_vocabulary) == 0:
        raise SessionConfigurationError("No vocabulary found for this user")

    # Use an opaque ID to group the question generation and review traces for
    # this practice session, without adding learner identifiers to Langfuse.
    langfuse_session_id = (
        uuid.uuid4().hex if ai_service.is_langfuse_tracing_enabled() else None
    )

    # ------ Call Question generator ------
    # pass communication_goal, practice_format, location,
    # available_vocabulary, age_band
    try:
        generated_batch: PracticeSessionQuestionBatch = ai_service.generate_questions(
            db,
            communication_goal,
            practice_format,
            location,
            user.age_band,
            available_vocabulary,
            langfuse_session_id=langfuse_session_id,
        )
    except (
        ai_service.LLMConfigurationError,
        ai_service.LLMProviderError,
        ValueError,
    ):
        raise QuestionGenerationUnavailableError(
            "Question generation is temporarily unavailable. Please try again."
        ) from None

    scenario = {
        "location": location,
        "questions": [
            question.model_dump(mode="json") for question in generated_batch.questions
        ],
    }
    if langfuse_session_id:
        scenario["langfuse_session_id"] = langfuse_session_id

    practice_session = dm.PracticeSession(
        user_id=request.user_id,
        communication_goal=communication_goal,
        practice_format=practice_format,
        scenario=scenario,
        session_status="active",
    )

    db.add(practice_session)
    db.commit()
    db.refresh(practice_session)

    return {
        "session_id": practice_session.session_id,
        "user_id": practice_session.user_id,
        "communication_goal": practice_session.communication_goal,
        "practice_format": practice_session.practice_format,
        "location": practice_session.scenario.get("location"),
        "session_status": practice_session.session_status,
        "summary": practice_session.summary,
        "questions": [
            question
            for question in practice_session.scenario.get("questions", [])
        ],
        "started_at": practice_session.started_at,
        "completed_at": practice_session.completed_at,
    }
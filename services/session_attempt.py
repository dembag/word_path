"""Exceptions raised while recording a session attempt."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from api_schemas import SubmitAnswer
import data_models as dm


class SessionAttemptError(Exception):
    """Base error for a session-attempt failure."""


class PracticeSessionNotFoundError(SessionAttemptError):
    """Raised when requested practice session does not exist."""


class SessionNotActiveError(SessionAttemptError):
    """Raised when an answer is submitted to an inactive session."""


class QuestionNotFoundError(SessionAttemptError):
    """Raised when the requested question is not part of the session."""


class InvalidAnswerTimestampError(SessionAttemptError):
    """Raised when answer prompt timestamps are invalid."""


def record_session_attempt(
    db: Session,
    session_id: int,
    answer: SubmitAnswer,
    session_answers: dict[int, list[dict[str, Any]]],
) -> int:
    """Validate and record an answer attempt, returning its response order."""

    current_practice_session = db.get(dm.PracticeSession, session_id)
    if current_practice_session is None:
        raise PracticeSessionNotFoundError("Practice session not found")

    if current_practice_session.session_status != "active":
        raise SessionNotActiveError("Cannot submit an answer to a completed session")

    questions = current_practice_session.scenario.get("questions", [])
    question_exists = any(
        question.get("question_id") == answer.question_id for question in questions
    )

    if not question_exists:
        raise QuestionNotFoundError("Question not found in this session")

    presented_at = answer.question_presented_at
    verbal_at = answer.verbal_prompt_at
    modeled_at = answer.modeled_prompt_at

    timestamps = [presented_at, verbal_at, modeled_at]
    if any(
        value is not None and (value.tzinfo is None or value.utcoffset() is None)
        for value in timestamps
    ):
        raise InvalidAnswerTimestampError(
            "Answer timestamps must include a timezone"
        )

    if verbal_at is not None and verbal_at < presented_at:
        raise InvalidAnswerTimestampError(
            "Verbal prompt cannot precede question presentation"
        )

    if modeled_at is not None and modeled_at < (verbal_at or presented_at):
        raise InvalidAnswerTimestampError(
            "Modeled prompt must follow question presentation and any verbal prompt"
        )

    support_level: str = (
        "modeled"
        if modeled_at is not None
        else "verbal_prompt" if verbal_at is not None else "independent"
    )
    answered_at = datetime.now(UTC)

    answers_for_session = session_answers.setdefault(session_id, [])
    event = {
        "question_id": answer.question_id,
        "answer_symbol_ids": answer.answer_symbol_ids.copy(),
        "support_level": support_level,
        "presented_at": presented_at,
        "verbal_prompt_at": verbal_at,
        "modeled_prompt_at": modeled_at,
        "answered_at": answered_at,
        "response_order": len(answers_for_session) + 1,
    }
    answers_for_session.append(event)

    return event["response_order"]

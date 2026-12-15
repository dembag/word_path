"""Application workflow for completing learner practice sessions."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

import data_models as dm
from services.session_review import add_session_review
from services.session_scoring import build_session_summary


class SessionCompletionError(Exception):
    """Base error for a session completion failure."""


class NoPracticeSessionFoundError(SessionCompletionError):
    """Raised when requested practice session does not exist."""


class PracticeSessionAlreadyCompletedError(SessionCompletionError):
    """Raised when requested session is already completed."""


def complete_practice_session(
    db: Session,
    session_id: int,
    session_answers: dict[int, list[dict[str, Any]]],
) -> dm.PracticeSession:
    """Complete a practice session and generate its optional review.

    Validates the session state, scores its recorded attempts, persists the
    completion summary, and clears the in-memory attempts before review generation.
    """

    practice_session = db.get(dm.PracticeSession, session_id)
    if practice_session is None:
        raise NoPracticeSessionFoundError("Practice session cannot be found")

    if practice_session.session_status == "completed":
        raise PracticeSessionAlreadyCompletedError(
            "Practice session is already completed"
        )

    # Build practice session summary
    practice_session.summary = build_session_summary(
        db,
        practice_session.scenario["questions"],
        session_answers.get(session_id, []),
    )

    # Update the database
    practice_session.session_status = "completed"
    practice_session.completed_at = datetime.now(UTC)

    db.commit()
    db.refresh(practice_session)

    session_answers.pop(session_id, None)

    # ------ Generate the review ------
    add_session_review(db, practice_session)

    return practice_session

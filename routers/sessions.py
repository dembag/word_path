"""API routes for starting and completing learner practice sessions."""

from typing import Annotated

from api_schemas import (
    AnswerRecorded,
    PracticeSessionResponse,
    PracticeSessionStartResponse,
    StartPracticeSession,
    SubmitAnswer,
)
from data_manager import get_db
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from services.session_attempt import (
    record_session_attempt,
    PracticeSessionNotFoundError,
    SessionNotActiveError,
    QuestionNotFoundError,
    InvalidAnswerTimestampError,
)
from services.session_completion import (
    complete_practice_session,
    NoPracticeSessionFoundError,
    PracticeSessionAlreadyCompletedError,
)
from services.session_start import (
    create_practice_session,
    LearnerNotFoundError,
    SessionConfigurationError,
    QuestionGenerationUnavailableError,
)


router = APIRouter()

session_answers: dict[int, list[dict]] = {}


# ------ Practice sessions ------
@router.post("/sessions", response_model=PracticeSessionStartResponse)
def start_session(
    start_practice_session: StartPracticeSession,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Start a practice session and translate service errors into HTTP responses.

    :param start_practice_session: The learner and configuration requested for
        the new session.
    :param db: Database session passed to the session-start service.
    :raises HTTPException: If the learner is missing, the requested
        configuration is invalid, or question generation is unavailable.
    :return: The created practice session response data.
    :rtype: dict[str, object]
    """
    try:
        return create_practice_session(db, start_practice_session)
    except LearnerNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from None
    except SessionConfigurationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from None
    except QuestionGenerationUnavailableError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from None


@router.post("/sessions/{session_id}/attempt", response_model=AnswerRecorded)
def user_attempt(
    session_id: int,
    answer: SubmitAnswer,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Records an answer attempt for an active practice session and translates
    service errors into HTTP responses.

    :param session_id: Identifier of the practice session that receives the answer.
    :param answer: Submitted answer payload containing the question, selected
        symbols, and prompt timing information.
    :param db: Database session dependency used to load the practice session.
    :raises HTTPException if:
        the practice session cannot be found,
        the practice session is not active,
        the submitted question is not part of the session,
        any supplied timestamp does not include timezone information,
        prompt timestamps are not in the required chronological order.
    :return: Confirmation data containing the session identifier, question
        identifier, response order, and recorded status.
    :rtype: dict[str, int | bool]
    """

    try:
        response_order = record_session_attempt(
            db,
            session_id,
            answer,
            session_answers,
        )
    except PracticeSessionNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from None
    except QuestionNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from None
    except SessionNotActiveError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from None
    except InvalidAnswerTimestampError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from None

    return {
        "session_id": session_id,
        "question_id": answer.question_id,
        "response_order": response_order,
        "recorded": True,
    }


@router.post(
    "/sessions/{session_id}/complete",
    response_model=PracticeSessionResponse,
)
def end_session(session_id: int, db: Annotated[Session, Depends(get_db)]):
    """
    Complete a practice session and translate service errors into HTTP responses.

    The completion service scores and persists the session. This route then adds
    the optional review and returns the completed session data.

    :param session_id: Identifier of the practice session to complete.
    :param db: Database session passed to the completion and review services.
    :raises HTTPException: If the session is missing or already completed.
    :return: Completed session data, including its summary and review status.
    :rtype: dict[str, object]
    """

    try:
        practice_session = complete_practice_session(
            db,
            session_id,
            session_answers,
        )
    except NoPracticeSessionFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from None
    except PracticeSessionAlreadyCompletedError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from None

    return {
        "session_id": practice_session.session_id,
        "user_id": practice_session.user_id,
        "communication_goal": practice_session.communication_goal,
        "practice_format": practice_session.practice_format,
        "location": practice_session.scenario.get("location"),
        "session_status": practice_session.session_status,
        "summary": practice_session.summary,
        "questions": practice_session.scenario.get("questions", []),
        "started_at": practice_session.started_at,
        "completed_at": practice_session.completed_at,
    }


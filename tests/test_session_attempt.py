from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

import data_models as dm
import routers.sessions as sessions
from api_schemas import SubmitAnswer


class FakeDatabase:
    def __init__(self, practice_session):
        self.practice_session = practice_session

    def get(self, model, session_id):
        if model is dm.PracticeSession and self.practice_session is not None:
            if session_id == self.practice_session.session_id:
                return self.practice_session
        return None


@pytest.fixture(autouse=True)
def clear_session_answers():
    sessions.session_answers.clear()
    yield
    sessions.session_answers.clear()


def make_practice_session(*, session_status="active"):
    return SimpleNamespace(
        session_id=41,
        session_status=session_status,
        scenario={"questions": [{"question_id": 3}]},
    )


def make_answer(
    *,
    question_id=3,
    presented_at=None,
    verbal_at=None,
    modeled_at=None,
):
    return SubmitAnswer(
        question_id=question_id,
        answer_symbol_ids=[8, 9],
        question_presented_at=presented_at or datetime(2026, 1, 1, tzinfo=UTC),
        verbal_prompt_at=verbal_at,
        modeled_prompt_at=modeled_at,
    )


@pytest.mark.parametrize(
    ("verbal_at", "modeled_at", "expected_support_level"),
    [
        (None, None, "independent"),
        (datetime(2026, 1, 1, 0, 0, 1, tzinfo=UTC), None, "verbal_prompt"),
        (
            datetime(2026, 1, 1, 0, 0, 1, tzinfo=UTC),
            datetime(2026, 1, 1, 0, 0, 2, tzinfo=UTC),
            "modeled",
        ),
    ],
)
def test_valid_attempt_records_support_and_increments_response_order(
    verbal_at, modeled_at, expected_support_level
):
    db = FakeDatabase(make_practice_session())
    answer = make_answer(verbal_at=verbal_at, modeled_at=modeled_at)

    result = sessions.user_attempt(41, answer, db)

    assert result == {
        "session_id": 41,
        "question_id": 3,
        "response_order": 1,
        "recorded": True,
    }
    event = sessions.session_answers[41][0]
    assert event["answer_symbol_ids"] == [8, 9]
    assert event["support_level"] == expected_support_level
    assert event["presented_at"] == answer.question_presented_at
    assert event["verbal_prompt_at"] == verbal_at
    assert event["modeled_prompt_at"] == modeled_at
    assert event["answered_at"].tzinfo is not None


def test_attempt_response_order_increments_for_each_recorded_answer():
    db = FakeDatabase(make_practice_session())
    answer = make_answer()

    first_result = sessions.user_attempt(41, answer, db)
    second_result = sessions.user_attempt(41, answer, db)

    assert first_result["response_order"] == 1
    assert second_result["response_order"] == 2
    assert [
        event["response_order"] for event in sessions.session_answers[41]
    ] == [1, 2]


@pytest.mark.parametrize(
    ("practice_session", "answer", "expected_status", "expected_detail"),
    [
        (
            None,
            make_answer(),
            404,
            "Practice session not found",
        ),
        (
            make_practice_session(session_status="completed"),
            make_answer(),
            409,
            "Cannot submit an answer to a completed session",
        ),
        (
            make_practice_session(),
            make_answer(question_id=99),
            404,
            "Question not found in this session",
        ),
        (
            make_practice_session(),
            make_answer(presented_at=datetime(2026, 1, 1)),
            422,
            "Answer timestamps must include a timezone",
        ),
        (
            make_practice_session(),
            make_answer(
                verbal_at=datetime(2025, 12, 31, 23, 59, 59, tzinfo=UTC),
            ),
            422,
            "Verbal prompt cannot precede question presentation",
        ),
        (
            make_practice_session(),
            make_answer(
                verbal_at=datetime(2026, 1, 1, 0, 0, 2, tzinfo=UTC),
                modeled_at=datetime(2026, 1, 1, 0, 0, 1, tzinfo=UTC),
            ),
            422,
            "Modeled prompt must follow question presentation and any verbal prompt",
        ),
    ],
)
def test_invalid_attempts_return_existing_http_errors_without_recording(
    practice_session, answer, expected_status, expected_detail
):
    db = FakeDatabase(practice_session)

    with pytest.raises(sessions.HTTPException) as error:
        sessions.user_attempt(41, answer, db)

    assert error.value.status_code == expected_status
    assert error.value.detail == expected_detail
    assert sessions.session_answers == {}

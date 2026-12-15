from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

import data_models as dm
import routers.sessions as sessions
import services.session_review as session_review


class FakeDatabase:
    def __init__(self, practice_session, symbols):
        self.practice_session = practice_session
        self.symbols = symbols
        self.commit_count = 0
        self.refresh_count = 0

    def get(self, model, record_id):
        if model is dm.PracticeSession:
            if self.practice_session and record_id == self.practice_session.session_id:
                return self.practice_session
            return None
        if model is dm.Symbol:
            return self.symbols.get(record_id)
        raise AssertionError(f"Unexpected model lookup: {model}")

    def commit(self):
        self.commit_count += 1

    def refresh(self, record):
        self.refresh_count += 1


@pytest.fixture(autouse=True)
def clear_session_answers():
    sessions.session_answers.clear()
    yield
    sessions.session_answers.clear()


def make_practice_session(*, session_status="active"):
    questions = [
        {
            "question_id": question_id,
            "question": f"Question {question_id}?",
            "available_symbol_ids": [1, 2, 3],
            "expected_response": [1],
        }
        for question_id in range(1, 6)
    ]
    return SimpleNamespace(
        session_id=41,
        user_id=7,
        communication_goal="requesting",
        practice_format="choice",
        session_status=session_status,
        scenario={"location": "home", "questions": questions},
        summary=None,
        started_at=datetime(2026, 1, 1, tzinfo=UTC),
        completed_at=None,
    )


def make_symbols():
    return {
        1: SimpleNamespace(symbol_id=1, word="ball"),
        2: SimpleNamespace(symbol_id=2, word="apple"),
        3: SimpleNamespace(symbol_id=3, word="car"),
    }


def make_attempt(question_id, response_ids, *, seconds_after_presentation, order):
    presented_at = datetime(2026, 1, 1, tzinfo=UTC)
    return {
        "question_id": question_id,
        "answer_symbol_ids": response_ids,
        "support_level": "independent",
        "presented_at": presented_at,
        "verbal_prompt_at": None,
        "modeled_prompt_at": None,
        "answered_at": presented_at + timedelta(seconds=seconds_after_presentation),
        "response_order": order,
    }


def test_completion_scores_first_attempt_and_preserves_retry_details(monkeypatch):
    practice_session = make_practice_session()
    db = FakeDatabase(practice_session, make_symbols())
    sessions.session_answers[41] = [
        make_attempt(1, [1], seconds_after_presentation=5, order=1),
        make_attempt(1, [2], seconds_after_presentation=8, order=2),
        make_attempt(2, [2], seconds_after_presentation=15, order=3),
    ]
    monkeypatch.setattr(
        session_review.ai_service,
        "generate_review",
        lambda summary, **kwargs: SimpleNamespace(review="A short review."),
    )

    result = sessions.end_session(41, db)

    assert result["session_status"] == "completed"
    assert practice_session.completed_at is not None
    assert result["summary"]["results"] == {
        "total_questions": 5,
        "answered_count": 2,
        "correct_count": 1,
        "accuracy": 50.0,
        "independent": 50.0,
        "verbal_prompt": 50.0,
        "modeled": 0.0,
    }

    first_result, second_result = result["summary"]["question_results"]
    assert first_result["response_ids"] == [1]
    assert first_result["correct"] is True
    assert first_result["independence"] == "independent"
    assert first_result["attempt_count"] == 2
    assert first_result["response_attempts"] == [
        {"response_ids": [1], "response_words": ["ball"]},
        {"response_ids": [2], "response_words": ["apple"]},
    ]
    assert second_result["response_ids"] == [2]
    assert second_result["correct"] is False
    assert second_result["independence"] == "verbal_prompt"
    assert result["summary"]["unanswered_questions"] == [
        {"question_id": 3, "question": "Question 3?"},
        {"question_id": 4, "question": "Question 4?"},
        {"question_id": 5, "question": "Question 5?"},
    ]
    assert result["summary"]["review"] == "A short review."
    assert result["summary"]["review_status"] == "available"
    assert 41 not in sessions.session_answers
    assert db.commit_count == 2
    assert db.refresh_count == 2


def test_completion_with_no_answers_reports_null_percentages(monkeypatch):
    practice_session = make_practice_session()
    db = FakeDatabase(practice_session, make_symbols())
    monkeypatch.setattr(
        session_review.ai_service,
        "generate_review",
        lambda summary, **kwargs: SimpleNamespace(review="No answers were recorded."),
    )

    result = sessions.end_session(41, db)

    assert result["summary"]["results"] == {
        "total_questions": 5,
        "answered_count": 0,
        "correct_count": 0,
        "accuracy": None,
        "independent": None,
        "verbal_prompt": None,
        "modeled": None,
    }
    assert result["summary"]["question_results"] == []
    assert [
        question["question_id"]
        for question in result["summary"]["unanswered_questions"]
    ] == [1, 2, 3, 4, 5]
    assert result["summary"]["review_status"] == "available"
    assert db.commit_count == 2


def test_review_failure_keeps_completed_measures_and_marks_review_unavailable(
    monkeypatch,
):
    practice_session = make_practice_session()
    db = FakeDatabase(practice_session, make_symbols())
    sessions.session_answers[41] = [
        make_attempt(1, [1], seconds_after_presentation=5, order=1),
    ]

    def fail_review(summary, **kwargs):
        raise session_review.ai_service.LLMProviderError("private provider details")

    monkeypatch.setattr(session_review.ai_service, "generate_review", fail_review)

    result = sessions.end_session(41, db)

    assert result["session_status"] == "completed"
    assert result["summary"]["results"]["answered_count"] == 1
    assert result["summary"]["results"]["correct_count"] == 1
    assert result["summary"]["review"] is None
    assert result["summary"]["review_status"] == "unavailable"
    assert 41 not in sessions.session_answers
    assert db.commit_count == 2


@pytest.mark.parametrize(
    ("practice_session", "expected_status", "expected_detail"),
    [
        (None, 404, "Practice session cannot be found"),
        (
            make_practice_session(session_status="completed"),
            409,
            "Practice session is already completed",
        ),
    ],
)
def test_completion_rejects_missing_or_already_completed_sessions(
    practice_session, expected_status, expected_detail
):
    db = FakeDatabase(practice_session, make_symbols())

    with pytest.raises(sessions.HTTPException) as error:
        sessions.end_session(41, db)

    assert error.value.status_code == expected_status
    assert error.value.detail == expected_detail
    assert db.commit_count == 0

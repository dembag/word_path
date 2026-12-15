from types import SimpleNamespace

import pytest

import ai_service
from api_schemas import (
    GeneratedQuestion,
    GeneratedQuestionBatch,
    PracticeSessionQuestion,
    UserSymbolResponse,
)


def make_question(
    *,
    question_id=1,
    location="home",
    question_format="choice",
    communication_goal="requesting",
    question_symbol_ids=None,
    available_symbol_ids=None,
    expected_response=None,
) -> PracticeSessionQuestion:
    return PracticeSessionQuestion(
        question_id=question_id,
        location=location,
        question_format=question_format,
        communication_goal=communication_goal,
        question="What would you like?",
        question_symbol_ids=question_symbol_ids or [1],
        available_symbol_ids=available_symbol_ids or [1, 2, 3],
        expected_response=expected_response or [1],
    )


def make_generated_question(
    *,
    location="home",
    available_words=None,
    correct_answer=None,
) -> GeneratedQuestion:
    available_words = available_words or ["word1", "word2", "word3"]
    correct_answer = correct_answer or [available_words[0]]
    return GeneratedQuestion(
        location=location,
        question_format="choice",
        communication_goal="requesting",
        question="What would you like?",
        question_key_words=["word1"],
        available_words=available_words,
        correct_answer=correct_answer,
    )


def make_generated_batch(*, first_question_available_words=None):
    return GeneratedQuestionBatch(
        questions=[
            make_generated_question(
                available_words=(
                    first_question_available_words if index == 0 else None
                ),
            )
            for index in range(5)
        ]
    )


def test_validate_questions_accepts_batch_and_preserves_question_numbers():
    questions = [make_question(question_id=index) for index in range(1, 6)]

    result = ai_service.validate_questions(
        questions,
        catalog_symbol_ids={1, 2, 3},
        available_vocabulary_ids={1, 2, 3},
        communication_goal="requesting",
        practice_format="choice",
        location="home",
    )

    assert result == questions
    assert [question.question_id for question in result] == [1, 2, 3, 4, 5]


def test_validate_questions_accepts_no_location_constraint():
    questions = [make_question(location=None)]

    result = ai_service.validate_questions(
        questions,
        catalog_symbol_ids={1, 2, 3},
        available_vocabulary_ids={1, 2, 3},
        communication_goal="requesting",
        practice_format="choice",
        location=None,
    )

    assert result[0].location is None


@pytest.mark.parametrize(
    ("question_changes", "goal", "practice_format", "location"),
    [
        ({"available_symbol_ids": [1, 2, 99]}, "requesting", "choice", "home"),
        (
            {"available_symbol_ids": [1, 3], "expected_response": [2]},
            "requesting",
            "choice",
            "home",
        ),
        ({"communication_goal": "sharing_information"}, "requesting", "choice", "home"),
        ({"question_format": "sentence"}, "requesting", "choice", "home"),
        ({"location": "school"}, "requesting", "choice", "home"),
    ],
)
def test_validate_questions_rejects_invalid_symbols_or_context(
    question_changes, goal, practice_format, location
):
    question = make_question(**question_changes)

    with pytest.raises(ValueError):
        ai_service.validate_questions(
            [question],
            {1, 2, 3},
            {1, 2, 3},
            goal,
            practice_format,
            location,
        )


def test_generate_questions_retries_once_with_validation_feedback(monkeypatch):
    invalid_batch = make_generated_batch(
        first_question_available_words=["invalid", "word2", "word3"]
    )
    valid_batch = make_generated_batch()
    responses = [invalid_batch, valid_batch]
    calls = []

    def fake_parse(**kwargs):
        calls.append(kwargs)
        batch = responses.pop(0)
        message = SimpleNamespace(refusal=False, parsed=batch)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(parse=fake_parse),
        )
    )
    monkeypatch.setattr(ai_service, "get_openai_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "OPENAI_MODEL", "test-model")
    monkeypatch.setattr(
        ai_service.data_manager,
        "prompt_catalog",
        lambda db: [
            {"symbol_id": index, "word": f"word{index}", "word_class": "noun"}
            for index in (1, 2, 3)
        ],
    )
    monkeypatch.setattr(
        ai_service.data_manager,
        "map_word_to_symbol",
        lambda db, word, source, available_ids=None: {
            "word1": 1,
            "word2": 2,
            "word3": 3,
            "invalid": 99,
        }[word],
    )

    vocabulary = [
        UserSymbolResponse(
            user_id=1,
            symbol_id=symbol_id,
            page="main",
            position=symbol_id,
            word=f"word{symbol_id}",
            word_class="noun",
        )
        for symbol_id in (1, 2, 3)
    ]

    result = ai_service.generate_questions(
        object(),
        communication_goal="requesting",
        practice_format="choice",
        location="home",
        age_band="6-9",
        available_vocabulary=vocabulary,
    )

    assert len(result.questions) == 5
    assert "outside the learner's vocabulary" in calls[1]["messages"][1]["content"]
    assert calls[0]["response_format"] is GeneratedQuestionBatch

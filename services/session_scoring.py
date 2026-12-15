"""Scoring and summary-building helpers for practice sessions."""

from typing import Any

import data_models as dm
from sqlalchemy.orm import Session


def build_session_summary(
    db: Session,
    session_questions: list[dict[str, Any]],
    session_attempts: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build scored results from session questions and recorded attempts."""

    attempts_by_question: dict[int, list[dict[str, Any]]] = {}
    for event in session_attempts:
        attempts_by_question.setdefault(event["question_id"], []).append(event)

    correct_count = 0
    answered_count = 0
    independent_count = 0
    verbal_count = 0
    modeled_count = 0
    summary_data = []

    for question in session_questions:
        attempts = attempts_by_question.get(question["question_id"], [])
        if not attempts:
            continue
        # Score the first submitted response. Keep later attempts in the saved
        # question details so retries remain available in the session summary.
        event = attempts[0]

        elapsed_seconds = (event["answered_at"] - event["presented_at"]).total_seconds()
        if elapsed_seconds < 0:
            continue

        answered_count += 1
        if event["answer_symbol_ids"] == question["expected_response"]:
            correct_count += 1

        if elapsed_seconds < 10:
            independence = "independent"
            independent_count += 1
        elif elapsed_seconds < 20:
            independence = "verbal_prompt"
            verbal_count += 1
        else:
            independence = "modeled"
            modeled_count += 1

        answer_words = []
        for symbol_id in event["answer_symbol_ids"]:
            symbol = db.get(dm.Symbol, symbol_id)
            if symbol is not None:
                answer_words.append(symbol.word)

        available_words = []
        for symbol_id in question["available_symbol_ids"]:
            symbol = db.get(dm.Symbol, symbol_id)
            if symbol is not None:
                available_words.append(symbol.word)

        expected_response_words = []
        for symbol_id in question["expected_response"]:
            symbol = db.get(dm.Symbol, symbol_id)
            if symbol is not None:
                expected_response_words.append(symbol.word)

        response_attempts = []
        for attempt in attempts:
            attempt_words = []
            for symbol_id in attempt["answer_symbol_ids"]:
                symbol = db.get(dm.Symbol, symbol_id)
                if symbol is not None:
                    attempt_words.append(symbol.word)
            response_attempts.append(
                {
                    "response_ids": attempt["answer_symbol_ids"],
                    "response_words": attempt_words,
                }
            )

        summary_data.append(
            {
                "question_id": question["question_id"],
                "question": question["question"],
                "available_ids": question["available_symbol_ids"],
                "available_words": available_words,
                "expected_response_ids": question["expected_response"],
                "expected_response_words": expected_response_words,
                "response_ids": event["answer_symbol_ids"],
                "response_words": answer_words,
                "correct": event["answer_symbol_ids"] == question["expected_response"],
                "independence": independence,
                "attempt_count": len(attempts),
                "response_attempts": response_attempts,
            }
        )

    correct_percent = (correct_count / answered_count) * 100 if answered_count else None
    independent_percent = (
        (independent_count / answered_count) * 100 if answered_count else None
    )
    verbal_percent = (verbal_count / answered_count) * 100 if answered_count else None
    modeled_percent = (modeled_count / answered_count) * 100 if answered_count else None

    return {
        "results": {
            "total_questions": len(session_questions),
            "answered_count": answered_count,
            "correct_count": correct_count,
            "accuracy": correct_percent,
            "independent": independent_percent,
            "verbal_prompt": verbal_percent,
            "modeled": modeled_percent,
        },
        "question_results": summary_data,
        "unanswered_questions": [
            {
                "question_id": question["question_id"],
                "question": question["question"],
            }
            for question in session_questions
            if question["question_id"] not in attempts_by_question
        ],
    }
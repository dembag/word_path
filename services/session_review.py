"""Optional AI review enrichment for completed practice sessions."""

import ai_service
import data_models as dm
from api_schemas import SummaryInformation
from sqlalchemy.orm import Session


def add_session_review(
    db: Session,
    practice_session: dm.PracticeSession,
) -> None:
    """Generate an optional review and save its availability with the session."""
    review = None
    review_status = "unavailable"

    summary_information = SummaryInformation(
        communication_goal=practice_session.communication_goal,
        practice_format=practice_session.practice_format,
        location=practice_session.scenario.get("location"),
        results=practice_session.summary["results"],
        question_results=practice_session.summary["question_results"],
    )

    try:
        generated_review = ai_service.generate_review(
            summary_information,
            langfuse_session_id=practice_session.scenario.get("langfuse_session_id"),
        )
    except (
        ai_service.LLMConfigurationError,
        ai_service.LLMProviderError,
        ValueError,
    ):
        pass
    else:
        review = generated_review.review
        review_status = "available"

    practice_session.summary = {
        **practice_session.summary,
        "review": review,
        "review_status": review_status,
    }
    db.commit()
    db.refresh(practice_session)
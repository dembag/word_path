from types import SimpleNamespace

import pytest

import routers.sessions as sessions
import services.session_start as session_start
from api_schemas import (
    PracticeSessionQuestion,
    PracticeSessionQuestionBatch,
    StartPracticeSession,
)


class FakeDatabase:
    def __init__(self, user):
        self.user = user
        self.added = []

    def get(self, model, user_id):
        return (
            self.user
            if self.user is not None and user_id == self.user.user_id
            else None
        )

    def add(self, value):
        self.added.append(value)

    def commit(self):
        pass

    def refresh(self, value):
        pass


def make_user(locations):
    return SimpleNamespace(
        user_id=7,
        communication_goals=["requesting"],
        starting_format="choice",
        locations=locations,
        age_band="6-9",
    )


def make_generated_batch(location):
    return PracticeSessionQuestionBatch(
        questions=[
            PracticeSessionQuestion(
                question_id=question_id,
                location=location,
                question_format="choice",
                communication_goal="requesting",
                question="What would you like?",
                question_symbol_ids=[1],
                available_symbol_ids=[1, 2, 3],
                expected_response=[1],
            )
            for question_id in range(1, 6)
        ]
    )


@pytest.fixture
def session_start_dependencies(monkeypatch):
    monkeypatch.setattr(
        session_start.data_manager,
        "get_user_vocabulary",
        lambda db, user_id: [object()],
    )

    def run(user, requested_location, choice_function=None):
        db = FakeDatabase(user)
        choice_calls = []
        generation_calls = []

        def choose(options):
            choice_calls.append(options)
            if choice_function is not None:
                return choice_function(options)
            return options[0]

        def generate(*args, **kwargs):
            generation_calls.append(args)
            return make_generated_batch(args[3])

        monkeypatch.setattr(session_start.random, "choice", choose)
        monkeypatch.setattr(session_start.ai_service, "generate_questions", generate)
        request = StartPracticeSession(
            user_id=user.user_id,
            communication_goal="requesting",
            practice_format="choice",
            location=requested_location,
        )
        result = sessions.start_session(request, db)
        return result, choice_calls, db, generation_calls

    return run


def test_saved_requested_location_is_accepted_without_random_location_choice(
    session_start_dependencies,
):
    locations = ["home", "school"]
    result, choice_calls, db, generation_calls = session_start_dependencies(
        make_user(locations), "school"
    )

    # The only random choice should be the existing fixture scenario selection.
    assert choice_calls == []
    assert generation_calls[0][3] == "school"
    assert result["location"] == "school"
    assert len(db.added) == 1
    assert db.added[0].scenario["location"] == "school"


def test_omitted_location_selects_one_of_the_saved_locations(
    session_start_dependencies,
):
    locations = ["home", "school"]
    selected_location = "school"

    result, choice_calls, db, generation_calls = session_start_dependencies(
        make_user(locations),
        None,
        choice_function=lambda options: (
            selected_location if options is locations else options[0]
        ),
    )

    assert choice_calls[0] is locations
    assert selected_location in choice_calls[0]
    assert generation_calls[0][3] == selected_location
    assert result["location"] == selected_location
    assert len(db.added) == 1
    assert db.added[0].scenario["location"] == selected_location


def test_no_saved_locations_does_not_select_a_location(session_start_dependencies):
    locations = []
    result, choice_calls, db, generation_calls = session_start_dependencies(
        make_user(locations), None
    )

    # Random choice is used only for the fixture scenario, not for location.
    assert choice_calls == []
    assert generation_calls[0][3] is None
    assert result["location"] is None
    assert len(db.added) == 1
    assert db.added[0].scenario["location"] is None


def test_missing_user_is_rejected():
    db = FakeDatabase(None)
    request = StartPracticeSession(
        user_id=99,
        communication_goal="requesting",
        practice_format="choice",
    )

    with pytest.raises(sessions.HTTPException) as error:
        sessions.start_session(request, db)

    assert error.value.status_code == 404
    assert error.value.detail == "User not found"
    assert db.added == []


def test_unsaved_requested_location_is_rejected(session_start_dependencies):
    with pytest.raises(sessions.HTTPException) as error:
        session_start_dependencies(make_user(["home"]), "school")

    assert error.value.status_code == 422
    assert error.value.detail == "Requested location is not saved in user's profile"


def test_generation_failure_returns_recoverable_error_without_saving_session(
    monkeypatch,
):
    user = make_user(["home"])
    db = FakeDatabase(user)
    request = StartPracticeSession(
        user_id=user.user_id,
        communication_goal="requesting",
        practice_format="choice",
        location="home",
    )
    monkeypatch.setattr(
        session_start.data_manager,
        "get_user_vocabulary",
        lambda db, user_id: [object()],
    )

    def fail_generation(*args, **kwargs):
        raise session_start.ai_service.LLMProviderError("private provider detail")

    monkeypatch.setattr(
        session_start.ai_service,
        "generate_questions",
        fail_generation,
    )

    with pytest.raises(sessions.HTTPException) as error:
        sessions.start_session(request, db)

    assert error.value.status_code == 503
    assert error.value.detail == (
        "Question generation is temporarily unavailable. Please try again."
    )
    assert db.added == []


def test_disabled_communication_goal_is_rejected(session_start_dependencies):
    user = make_user(["home"])
    user.communication_goals = []

    with pytest.raises(sessions.HTTPException) as error:
        session_start_dependencies(user, "home")

    assert error.value.status_code == 422
    assert error.value.detail == (
        "Requested communication goal is not enabled in user's profile"
    )


def test_unselected_practice_format_is_rejected(session_start_dependencies):
    user = make_user(["home"])
    user.starting_format = "sentence"

    with pytest.raises(sessions.HTTPException) as error:
        session_start_dependencies(user, "home")

    assert error.value.status_code == 422
    assert error.value.detail == (
        "Requested session format is not selected in user's profile"
    )


def test_no_vocabulary_is_rejected(monkeypatch, session_start_dependencies):
    monkeypatch.setattr(
        session_start.data_manager,
        "get_user_vocabulary",
        lambda db, user_id: [],
    )

    with pytest.raises(sessions.HTTPException) as error:
        session_start_dependencies(make_user(["home"]), "home")

    assert error.value.status_code == 422
    assert error.value.detail == "No vocabulary found for this user"

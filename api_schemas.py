""" Schema classes used by api routes."""
from datetime import datetime


from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing import Annotated, Any, Literal

SESSION_QUESTION_COUNT = 5

AgeBand = Literal["0-5", "6-9", "10-13", "14-17", "18+"]
CardSize = Literal["small", "medium", "large"]
CommunicationGoal = Literal[
    "requesting",
    "sharing_information",
    "social_interaction",
    "communication_repair",
]
PracticeFormat = Literal["choice", "sentence"]
PromptDisplay = Literal["text_only", "symbols_and_text"]
SessionStatus = Literal["active", "completed"]
SupportLevel = Literal["independent", "verbal_prompt", "modeled"]

NonBlankStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


# ------ User schema ------
# Fields returned when creating AND returning user information
class UserBase(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    age_band: AgeBand
    prompt_display: PromptDisplay = "symbols_and_text"
    starting_format: PracticeFormat = "choice"
    locations: list[str] = Field(default_factory=list)
    communication_goals: list[CommunicationGoal] = Field(default_factory=list)
    card_size: CardSize = "medium"


class UserCreate(UserBase):
    pass


# Used for updating the user's profile
class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    age_band: AgeBand | None = None
    prompt_display: PromptDisplay | None = None
    starting_format: PracticeFormat | None = None
    locations: list[str] | None = None
    communication_goals: list[CommunicationGoal] | None = None
    card_size: CardSize | None = None


# Returned from API query
class UserResponse(UserBase):
    # Allows access by dot notation to work eg. user.name
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    created_at: datetime


# ------ Symbol schema ------
class SymbolBase(BaseModel):
    word: str = Field(min_length=1, max_length=20)
    word_class: str = Field(min_length=3, max_length=20)
    source: str | None = Field(max_length=100, default=None)
    source_id: str | None = Field(max_length=100, default=None)

    # Path to image file
    image_reference: str = Field(min_length=5, max_length=200)

    author: str | None = Field(max_length=50, default=None)
    license: str | None = Field(max_length=50, default=None)

    # Formatted symbol credits
    attribution: str | None = Field(max_length=200, default=None)


class SymbolResponse(SymbolBase):
    # Allows access by dot notation to work eg. user.name
    model_config = ConfigDict(from_attributes=True)

    symbol_id: int


class UserSymbolBase(BaseModel):
    # Allows access by dot notation to work eg. user.name
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    symbol_id: int
    page: str = Field(min_length=1, max_length=20)
    position: int


class UserSymbolResponse(BaseModel):
    # Allows access by dot notation to work eg. user.name
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    symbol_id: int
    page: str = Field(min_length=1, max_length=20)
    position: int
    word: str = Field(min_length=1, max_length=20)
    word_class: str = Field(min_length=1, max_length=20)


class VocabularyReorder(BaseModel):
    sections: dict[Literal["personal", "core", "general"], list[int]]


# ------ Question schema ------
class LearnerQuestion(BaseModel):
    question_id: int
    location: NonBlankStr | None = Field(
        max_length=20,
        default=None,
        description="Setting of the question, null if none",
    )
    question_format: PracticeFormat
    communication_goal: CommunicationGoal
    question: NonBlankStr = Field(
        description="Question text in plain words, never IDs",
    )
    question_symbol_ids: list[int] = Field(
        min_length=1,
        description="Ordered catalog IDs for the key words of the question. "
        "Omit words with no symbol. Must not contain the answer or any option.",
    )
    available_symbol_ids: list[int] = Field(
        min_length=1,
        description="Answer options: 1 correct symbol + 2-3 distractors",
    )
    expected_response: list[int] = Field(
        min_length=1,
        description="The symbol that correctly answer the question. Must also be in "
        "available_symbol_ids",
    )


class GeneratedQuestion(BaseModel):
    # Allows access by dot notation to work eg. user.name
    location: NonBlankStr | None = Field(
        max_length=20,
        default=None,
        description="Setting of the question, null if none",
    )
    question_format: PracticeFormat
    communication_goal: CommunicationGoal
    question: NonBlankStr = Field(
        description="Question text in plain words, never IDs",
    )
    question_key_words: list[NonBlankStr] = Field(
        min_length=1,
        description="Ordered key words of the question. ",
    )
    available_words: list[NonBlankStr] = Field(
        min_length=1,
        description="Answer options: 1 correct answer + 2-3 distractors",
    )
    correct_answer: list[NonBlankStr] = Field(
        min_length=1,
        description="The correct answer, which is in available_words",
    )


class GeneratedQuestionBatch(BaseModel):
    questions: list[GeneratedQuestion] = Field(
        min_length=SESSION_QUESTION_COUNT,
        max_length=SESSION_QUESTION_COUNT,
    )


# ------ Practice session schema ------
class PracticeSessionBase(BaseModel):
    communication_goal: CommunicationGoal
    practice_format: PracticeFormat
    location: str | None = Field(max_length=20, default=None)
    session_status: SessionStatus = Field(default="active")
    summary: dict[str, Any] | None = None


class PracticeSessionResponse(PracticeSessionBase):
    # Allows access by dot notation to work eg. user.name
    model_config = ConfigDict(from_attributes=True)

    session_id: int
    user_id: int
    questions: list[LearnerQuestion] = Field(
        min_length=SESSION_QUESTION_COUNT,
        max_length=SESSION_QUESTION_COUNT,
    )
    started_at: datetime
    completed_at: datetime | None


class PracticeSessionQuestion(LearnerQuestion):
    expected_response: list[int] = Field(min_length=1)


class PracticeSessionQuestionBatch(BaseModel):
    questions: list[PracticeSessionQuestion] = Field(
        min_length=SESSION_QUESTION_COUNT,
        max_length=SESSION_QUESTION_COUNT,
    )


class PracticeSessionStartResponse(PracticeSessionResponse):
    questions: list[PracticeSessionQuestion] = Field(
        min_length=SESSION_QUESTION_COUNT,
        max_length=SESSION_QUESTION_COUNT,
    )


class StartPracticeSession(BaseModel):
    user_id: int
    communication_goal: CommunicationGoal
    practice_format: PracticeFormat
    location: str | None = Field(max_length=20, default=None)


# ----- Answer schema -----
class SubmitAnswer(BaseModel):
    question_id: int
    answer_symbol_ids: list[int] = Field(min_length=1)
    question_presented_at: datetime
    verbal_prompt_at: datetime | None = None
    modeled_prompt_at: datetime | None = None


class AnswerRecorded(BaseModel):
    session_id: int
    question_id: int
    response_order: int
    recorded: Literal[True]


# ------ Session Summary Generation schema ------
class SummaryInformation(BaseModel):
    communication_goal: CommunicationGoal
    practice_format: PracticeFormat
    location: str | None = Field(max_length=20, default=None)
    results: dict[str, Any]
    question_results: list[dict[str, Any]]


class GeneratedReview(BaseModel):
    review: str = Field(min_length=1)

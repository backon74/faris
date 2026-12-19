"""Request and response shapes of the API (design contract, Section 5).

These are the source of the OpenAPI schema that shared/api.ts follows.
Never rename a field here without a contract change.
"""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

UiLanguage = Literal["en", "ar"]
AnswerLanguage = Literal["en", "ar", "mixed"]
AnswerPath = Literal["fact", "rag", "followup", "referral", "error"]
Sender = Literal["student", "faris"]
ProfileField = Literal["nationality", "residency", "major", "year", "is_commuter"]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- Chat


class HistoryItem(Request):
    sender: Sender
    content: str = Field(max_length=8000)


class ChatRequest(Request):
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: UUID | None = None
    history: list[HistoryItem] = Field(default_factory=list, max_length=8)
    ui_language: UiLanguage


class Source(BaseModel):
    ref: str | None = Field(description='"P3" for the marker [P3] on the rag path; null for a fact')
    kind: Literal["passage", "fact"]
    id: UUID
    title: str
    url: str
    last_verified: date
    term: str | None


class Followup(BaseModel):
    question: str
    field: ProfileField


class Referral(BaseModel):
    office: str
    email: str | None
    phone: str | None
    location: str | None
    helpdesk_url: str | None


class ChatFinal(BaseModel):
    log_id: UUID
    conversation_id: UUID | None
    path: AnswerPath
    language: AnswerLanguage
    answer: str
    headline: str | None
    sources: list[Source]
    followup: Followup | None
    referral: Referral | None
    mascot_state: Literal["answering", "unsure"]


class StateEvent(BaseModel):
    state: Literal["thinking"] = "thinking"


class MetaEvent(BaseModel):
    path: AnswerPath


class TokenEvent(BaseModel):
    text: str


# ------------------------------------------------------------- Ratings


class RatingRequest(Request):
    log_id: UUID
    rating: Literal[1, -1]


# -------------------------------------------------------------- Speech


class Transcript(BaseModel):
    text: str
    language: AnswerLanguage


class SpeechRequest(Request):
    text: str = Field(min_length=1, max_length=5000)
    language: UiLanguage


# ------------------------------------------------------------- Profile


class ProfileFields(BaseModel):
    nationality: str | None = None
    residency: Literal["resident", "non_resident"] | None = None
    major: str | None = None
    year: int | None = Field(default=None, ge=1, le=6)
    is_commuter: bool | None = None
    preferred_language: UiLanguage | None = None


class ProfileRequest(ProfileFields, Request):
    """Every field is sent; null clears it. consent is needed the first time."""

    consent: Literal[True] | None = None


class Profile(ProfileFields):
    consent_at: datetime


# ------------------------------------------------------- Conversations


class ConversationSummary(BaseModel):
    id: UUID
    created_at: datetime
    first_question: str


class SavedMessage(BaseModel):
    sender: Sender
    content: str
    path: AnswerPath | None
    headline: str | None
    sources: list[Source] | None
    followup: Followup | None
    referral: Referral | None
    created_at: datetime

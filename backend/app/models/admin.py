"""Request and response shapes of the admin endpoints (design contract,
Section 5, FR8, FR9, FR16, FR17). Used by the dashboard under web/app/admin."""

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["draft", "published", "archived"]
Category = Literal[
    "office_hours", "facility_hours", "fees", "deadlines", "admissions",
    "registration", "advising", "visa_residency", "travel", "general",
]  # fmt: skip
Lang = Literal["en", "ar", "mixed"]
ReviewStatus = Literal["open", "resolved", "dismissed"]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ------------------------------------------------------------- Facts


class QuestionForm(Body):
    language: Lang
    text: str = Field(min_length=1, max_length=500)


class FactFields(Body):
    category: Category
    term_code: str | None = None
    headline_en: str | None = Field(default=None, max_length=80)
    headline_ar: str | None = Field(default=None, max_length=80)
    answer_en: str = Field(min_length=1)
    answer_ar: str = Field(min_length=1)
    event_date: date | None = None
    applies_to: dict[str, Any] = Field(default_factory=dict)
    office_id: UUID
    source_url: str = Field(min_length=1)
    last_verified: date
    status: Status = "draft"


class FactCreate(FactFields):
    fact_key: str = Field(min_length=1, pattern=r"^[a-z0-9_]+$")
    question_forms: list[QuestionForm] = Field(min_length=1)


class FactUpdate(Body):
    """Only the fields sent change. question_forms, when sent, replaces the list."""

    fact_key: str | None = Field(default=None, min_length=1, pattern=r"^[a-z0-9_]+$")
    category: Category | None = None
    term_code: str | None = None
    headline_en: str | None = None
    headline_ar: str | None = None
    answer_en: str | None = Field(default=None, min_length=1)
    answer_ar: str | None = Field(default=None, min_length=1)
    event_date: date | None = None
    applies_to: dict[str, Any] | None = None
    office_id: UUID | None = None
    source_url: str | None = None
    last_verified: date | None = None
    status: Status | None = None
    question_forms: list[QuestionForm] | None = Field(default=None, min_length=1)


class Fact(BaseModel):
    id: UUID
    fact_key: str
    category: Category
    term_code: str | None
    headline_en: str | None
    headline_ar: str | None
    answer_en: str
    answer_ar: str
    event_date: date | None
    applies_to: dict[str, Any]
    office_id: UUID
    source_url: str
    last_verified: date
    status: Status
    question_forms: list[QuestionForm]
    updated_at: datetime


# --------------------------------------------------------- Documents


class DocumentCreate(Body):
    title_en: str = Field(min_length=1)
    title_ar: str = Field(min_length=1)
    doc_type: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    office_id: UUID | None = None
    term_code: str | None = None
    last_verified: date
    status: Status = "draft"


class DocumentUpdate(Body):
    title_en: str | None = Field(default=None, min_length=1)
    title_ar: str | None = Field(default=None, min_length=1)
    doc_type: str | None = Field(default=None, min_length=1)
    source_url: str | None = Field(default=None, min_length=1)
    office_id: UUID | None = None
    term_code: str | None = None
    last_verified: date | None = None
    status: Status | None = None


class Document(BaseModel):
    id: UUID
    title_en: str
    title_ar: str
    doc_type: str
    source_url: str
    office_id: UUID | None
    term_code: str | None
    last_verified: date
    status: Status
    passages: int
    updated_at: datetime


# ----------------------------------------------------------- Offices


class OfficeCreate(Body):
    name_en: str = Field(min_length=1)
    name_ar: str = Field(min_length=1)
    email: str | None = None
    phone: str | None = None
    location_en: str | None = None
    location_ar: str | None = None
    hours_en: str | None = None
    hours_ar: str | None = None
    helpdesk_url: str | None = None


class OfficeUpdate(Body):
    name_en: str | None = Field(default=None, min_length=1)
    name_ar: str | None = Field(default=None, min_length=1)
    email: str | None = None
    phone: str | None = None
    location_en: str | None = None
    location_ar: str | None = None
    hours_en: str | None = None
    hours_ar: str | None = None
    helpdesk_url: str | None = None


class Office(OfficeCreate):
    model_config = ConfigDict(extra="ignore")
    id: UUID
    updated_at: datetime


# ------------------------------------------------------------- Terms


class TermCreate(Body):
    code: str = Field(min_length=2, max_length=10, pattern=r"^[A-Z]{2}\d{2}$")
    name_en: str = Field(min_length=1)
    name_ar: str = Field(min_length=1)
    starts_on: date
    ends_on: date


class TermUpdate(Body):
    name_en: str | None = Field(default=None, min_length=1)
    name_ar: str | None = Field(default=None, min_length=1)
    starts_on: date | None = None
    ends_on: date | None = None


class Term(TermCreate):
    model_config = ConfigDict(extra="ignore")
    updated_at: datetime


# ------------------------------------------------------------ Review


class ReviewItem(BaseModel):
    id: UUID
    log_date: date
    question_text: str
    rewritten_question: str | None
    language: Lang | None
    answer_text: str | None
    path: Literal["fact", "rag", "followup", "referral", "error"]
    top_score: float | None
    rating: int | None
    citation_failed: bool
    referred_office: str | None
    review_status: ReviewStatus


class ReviewUpdate(Body):
    review_status: ReviewStatus


# ------------------------------------------------------------- Stats


class DayStats(BaseModel):
    day: date
    questions: int
    fact: int
    rag: int
    followup: int
    referral: int
    error: int
    citation_failed: int
    helpful: int
    not_helpful: int
    median_total_ms: int | None
    median_first_token_ms: int | None


# ---------------------------------------------------------- Settings


class SettingsUpdate(Body):
    """Only the keys sent change."""

    small_model: str | None = Field(default=None, min_length=1)
    large_model: str | None = Field(default=None, min_length=1)
    embedding_model: str | None = Field(default=None, min_length=1)
    reranker_model: str | None = Field(default=None, min_length=1)
    fact_threshold: float | None = Field(default=None, ge=0, le=1)
    fact_margin: float | None = Field(default=None, ge=0, le=1)
    evidence_threshold: float | None = Field(default=None, ge=0, le=1)
    passages_k: int | None = Field(default=None, ge=1, le=20)
    rrf_k: int | None = Field(default=None, ge=1, le=1000)


# ------------------------------------------------------------ Ingest


class IngestReport(BaseModel):
    documents: int
    passages_written: int
    texts_embedded: int
    failed: dict[str, str] = Field(description="source_url: reason, for documents that could not be fetched")

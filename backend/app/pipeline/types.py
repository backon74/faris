"""Shapes passed between the pipeline steps (design contract, Section 6)."""

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal
from uuid import UUID

Language = Literal["en", "ar", "mixed"]
AnswerLanguage = Literal["en", "ar"]
ProfileField = Literal["nationality", "residency", "major", "year", "is_commuter"]
PROFILE_FIELDS: tuple[ProfileField, ...] = ("nationality", "residency", "major", "year", "is_commuter")

# A profile as the database functions read it: {"nationality": "saudi", ...}.
# Fields the student has not given are left out.
Profile = dict[str, Any]


@dataclass(frozen=True)
class Passage:
    id: UUID
    heading: str | None
    text_en: str
    applies_to: dict[str, Any]
    title_en: str
    title_ar: str
    url: str
    last_verified: date
    term_en: str | None
    term_ar: str | None
    office_id: UUID | None
    rrf_score: float
    dense_similarity: float


@dataclass(frozen=True)
class FactCandidate:
    fact_id: UUID
    fact_key: str
    term_code: str | None
    event_date: date | None
    similarity: float
    missing_fields: list[str] = field(default_factory=list)


def profile_missing(applies_to: dict[str, Any], profile: Profile) -> list[str]:
    """The fields of applies_to that the profile does not give (as the SQL function)."""
    return sorted(field for field in applies_to if profile.get(field) is None)

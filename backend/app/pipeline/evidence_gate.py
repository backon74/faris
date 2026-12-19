"""Evidence Gate (design contract, Section 6, step 5). Rules in order."""

from dataclasses import dataclass
from typing import Literal

from app.pipeline.types import ProfileField

Action = Literal["referral", "followup", "answer"]
REFER_TOPICS = {"legal", "visa", "personal", "out_of_scope"}


@dataclass(frozen=True)
class GateDecision:
    action: Action
    field: ProfileField | None = None  # the field to ask about, for a follow-up
    general: bool = False  # answer for every case, because the student declined a detail


def decide(
    topic: str,
    missing_fields: list[str],
    not_to_ask: set[str],
    evidence_score: float | None,
    evidence_threshold: float,
) -> GateDecision:
    # (a) Legal, visa, personal or out of scope.
    if topic in REFER_TOPICS:
        return GateDecision("referral")
    # (b) A needed profile field is missing: ask once, then answer for every case.
    general = False
    for field in missing_fields:
        if field not in not_to_ask:
            return GateDecision("followup", field=field)  # type: ignore[arg-type]
        general = True
    # (c) Not enough evidence: refer when unsure (FR3).
    if evidence_score is None or evidence_score < evidence_threshold:
        return GateDecision("referral")
    # (d) Answer.
    return GateDecision("answer", general=general)

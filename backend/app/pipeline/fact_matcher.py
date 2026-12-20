"""Fact Matcher (design contract, Section 6, step 2). No language model call."""

import re
from dataclasses import dataclass
from datetime import date

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

from app.pipeline.types import FactCandidate, Profile
from app.services.embeddings import to_pgvector

MATCH_COUNT = 10
# "Can I take a semester off?" is close to "When does the semester start?" for the embedding model.
ABOUT_TIME = re.compile(
    r"\b(when|dates?|deadlines?|until|till|too late|still|(what|which|last|first) day|how many days|start today"
    r"|today|tomorrow|this week|next week)\b|متى|موعد|مواعيد|تاريخ|أي يوم|آخر يوم|أول يوم|لين متى",
    re.IGNORECASE,
)


def about_time(*questions: str) -> bool:
    return any(ABOUT_TIME.search(question) for question in questions)


@dataclass(frozen=True)
class FactResult:
    best: FactCandidate | None  # the fact to answer with, if it passed the threshold and margin
    top_score: float | None


def pick_term(group: list[FactCandidate], today: date, current_term: str | None) -> FactCandidate:
    """One fact per fact_key: the earliest event_date that is today or later,
    otherwise the current term, otherwise the best match. When the question
    names a term, match_facts has already kept only that term."""
    upcoming = [c for c in group if c.event_date is not None and c.event_date >= today]
    if upcoming:
        return min(upcoming, key=lambda c: c.event_date)
    current = [c for c in group if c.term_code == current_term]
    if current:
        return current[0]
    return max(group, key=lambda c: c.similarity)


def decide(
    candidates: list[FactCandidate], today: date, current_term: str | None, threshold: float, margin: float
) -> FactResult:
    if not candidates:
        return FactResult(None, None)
    groups: dict[str, list[FactCandidate]] = {}
    for candidate in candidates:
        groups.setdefault(candidate.fact_key, []).append(candidate)
    ranked = sorted(((max(c.similarity for c in group), key) for key, group in groups.items()), reverse=True)
    score, key = ranked[0]
    runner_up = ranked[1][0] if len(ranked) > 1 else 0.0
    if score < threshold or score - runner_up < margin:
        return FactResult(None, score)
    chosen = pick_term(groups[key], today, current_term)
    return FactResult(FactCandidate(**{**chosen.__dict__, "similarity": score}), score)


async def candidates(
    connection: AsyncConnection,
    embedding: list[float] | None,
    question: str,
    profile: Profile,
    term_code: str | None,
) -> list[FactCandidate]:
    """match_facts with the embedding, or match_facts_trgm when the embedding
    API failed (NFR8)."""
    if embedding is not None:
        sql = "select * from public.match_facts(%s::extensions.vector, %s, %s, %s)"
        query = to_pgvector(embedding)
    else:
        sql = "select * from public.match_facts_trgm(%s, %s, %s, %s)"
        query = question
    rows = await (await connection.execute(sql, (query, Jsonb(profile), term_code, MATCH_COUNT))).fetchall()
    return [
        FactCandidate(
            fact_id=row["fact_id"],
            fact_key=row["fact_key"],
            term_code=row["term_code"],
            event_date=row["event_date"],
            similarity=float(row["similarity"]),
            missing_fields=list(row["missing_fields"] or []),
        )
        for row in rows
    ]

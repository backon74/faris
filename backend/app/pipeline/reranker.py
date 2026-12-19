"""Reranker (design contract, Section 6, step 4).

Semester 1: no API call. The top passages_k passages by RRF rank pass
through unchanged, so the rest of the pipeline stays the same when the real
reranker (bge-reranker-v2-m3) is added in Semester 2.
"""

from app.pipeline.types import Passage


def rerank(question: str, passages: list[Passage], k: int) -> list[Passage]:
    return passages[:k]


def evidence_score(passages: list[Passage]) -> float | None:
    """The best reranker score; in Semester 1 the best dense cosine similarity."""
    return max((p.dense_similarity for p in passages), default=None)

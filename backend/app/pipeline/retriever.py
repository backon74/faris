"""Hybrid Retriever (design contract, Section 6, step 3)."""

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

from app.pipeline.types import Passage, Profile
from app.services.embeddings import to_pgvector

MATCH_COUNT = 20

SQL = """
select s.passage_id, s.rrf_score, s.dense_similarity,
       p.heading, p.text_en, p.applies_to,
       d.title_en, d.title_ar, d.source_url, d.last_verified, d.office_id,
       t.name_en as term_en, t.name_ar as term_ar
from public.hybrid_search(%s::extensions.vector, %s, %s, %s, %s) s
join public.passages p on p.id = s.passage_id
join public.documents d on d.id = p.document_id
left join public.terms t on t.code = d.term_code
order by s.rrf_score desc, s.passage_id
"""


async def retrieve(
    connection: AsyncConnection, embedding: list[float], question_en: str, profile: Profile, rrf_k: int
) -> list[Passage]:
    rows = await (
        await connection.execute(
            SQL, (to_pgvector(embedding), question_en, Jsonb(profile), MATCH_COUNT, rrf_k)
        )
    ).fetchall()
    return [
        Passage(
            id=row["passage_id"],
            heading=row["heading"],
            text_en=row["text_en"],
            applies_to=row["applies_to"],
            title_en=row["title_en"],
            title_ar=row["title_ar"],
            url=row["source_url"],
            last_verified=row["last_verified"],
            term_en=row["term_en"],
            term_ar=row["term_ar"],
            office_id=row["office_id"],
            rrf_score=float(row["rrf_score"]),
            dense_similarity=float(row["dense_similarity"]),
        )
        for row in rows
    ]

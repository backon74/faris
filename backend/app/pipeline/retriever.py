"""Hybrid Retriever (design contract, Section 6, step 3).

Searches with the question in the student's language and, when that is not
English, with its English form too, because the passages are English. A
question about a major is searched among the passages of that major and those
for everyone. A course code in the question ("FINC 231") finds the passage
of that course directly: a code has no meaning for the embedding model.
"""

import re
from dataclasses import replace

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

from app.pipeline.types import Passage, Profile
from app.services.embeddings import to_pgvector

MATCH_COUNT = 20
MAX_CODES = 3
GENERAL_PLACES = 3
MAX_OTHER_MAJORS = 3  # passages about single majors, when the question names none
CODE = re.compile(
    r"\b(?!need|have|take|than|with|over|only|from|cost|room)([a-z]{4})[ -]?(\d{3}[a-z]?)\b", re.IGNORECASE
)

# "How much does the BBA in Finance program cost?": the name of the major pulls the search to its
# catalog, so the pages for everyone are searched without it.
MAJOR_NAME = re.compile(
    r"\b(?:in |for |of |the )*(?:(?:bba|bsc|ba|bachelor(?:'s)?(?: of \w+(?: \w+)?)?)(?: degree)? in )?"
    r"(?:computer science|computer engineering|software engineering|cyber ?security"
    r"|data science(?:(?: and|,| &) (?:ai|artificial intelligence))?|artificial intelligence"
    r"|(?:civil|mechanical|industrial) engineering|finance|management"
    r"|digital marketing(?:(?: and| &) social media)?|accounting(?:(?: and| &)? technology)?"
    r"|multimedia design)\b",
    re.IGNORECASE,
)

COLUMNS = """p.id as passage_id, p.heading, p.text_en, p.applies_to,
       d.title_en, d.title_ar, d.source_url, d.last_verified, d.office_id,
       t.name_en as term_en, t.name_ar as term_ar"""

SEARCH_SQL = f"""
select s.rrf_score, s.dense_similarity, {COLUMNS}
from public.hybrid_search(%s::extensions.vector, %s, %s, %s, %s) s
join public.passages p on p.id = s.passage_id
join public.documents d on d.id = p.document_id
left join public.terms t on t.code = d.term_code
order by s.rrf_score desc, s.passage_id
"""

# A score of 1 says that the course was found by its code.
COURSE_SQL = f"""
select 1.0 as rrf_score, 1.0 as dense_similarity, {COLUMNS}
from public.passages p
join public.documents d on d.id = p.document_id
left join public.terms t on t.code = d.term_code
where d.status = 'published' and d.doc_type = 'courses'
  and split_part(p.heading, ' ', 1) || ' ' || split_part(p.heading, ' ', 2) = any(%s::text[])
order by p.position
"""


# The first passage of a catalog has the credits of the program and of every group.
OVERVIEW_SQL = f"""
select 1.0 as rrf_score, 0.0 as dense_similarity, {COLUMNS}
from public.passages p
join public.documents d on d.id = p.document_id
left join public.terms t on t.code = d.term_code
where d.status = 'published' and d.doc_type = 'catalog' and p.position = 1
  and p.applies_to -> 'major' ?| %s::text[]
"""


def course_codes(*texts: str) -> list[str]:
    """Course codes in the order they are written, as the catalog writes them."""
    found = (f"{a.upper()} {b.upper()}" for text in texts for a, b in CODE.findall(text))
    return list(dict.fromkeys(found))[:MAX_CODES]


def without_major(question_en: str) -> str:
    """The question for the pages that are for everyone."""
    return re.sub(r"\s+", " ", MAJOR_NAME.sub(" ", question_en)).strip()


def _passage(row: dict) -> Passage:
    return Passage(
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


async def courses(connection: AsyncConnection, codes: list[str]) -> list[Passage]:
    """The passages of the courses named in the question."""
    if not codes:
        return []
    rows = await (await connection.execute(COURSE_SQL, (codes,))).fetchall()
    return [_passage(row) for row in rows]


async def overviews(connection: AsyncConnection, majors: list[str]) -> list[Passage]:
    """The overview of each major in the question. Their score is 0, so they
    alone are never enough evidence."""
    if not majors:
        return []
    rows = await (await connection.execute(OVERVIEW_SQL, (majors,))).fetchall()
    return sorted(map(_passage, rows), key=lambda p: majors.index(p.applies_to["major"][0]))


async def retrieve(
    connection: AsyncConnection,
    embeddings: list[list[float]],
    question_en: str,
    profile: Profile,
    rrf_k: int,
) -> list[Passage]:
    """One search for each embedding, joined by adding up the scores."""
    found: dict = {}
    for embedding in embeddings:
        parameters = (to_pgvector(embedding), question_en, Jsonb(profile), MATCH_COUNT, rrf_k)
        rows = await (await connection.execute(SEARCH_SQL, parameters)).fetchall()
        for passage in map(_passage, rows):
            known = found.get(passage.id)
            if known:
                passage = replace(
                    known,
                    rrf_score=known.rrf_score + passage.rrf_score,
                    dense_similarity=max(known.dense_similarity, passage.dense_similarity),
                )
            found[passage.id] = passage
    by_rank = sorted(found.values(), key=lambda p: (-p.rrf_score, str(p.id)))
    # Rank fusion favors passages that are in both lists, and a common word such as "Finance" puts
    # many in the keyword list. The closest passages in meaning take turns with them, so the one
    # about careers is kept when a student asks about jobs.
    by_meaning = sorted(found.values(), key=lambda p: (-p.dense_similarity, str(p.id)))
    return join([], [by_rank, by_meaning])


def join(named: list[Passage], searches: list[list[Passage]]) -> list[Passage]:
    """The named courses first, then the searches in turn, so that a question
    about two majors gets passages of both."""
    joined = {passage.id: passage for passage in named}
    for rank in range(max(map(len, searches), default=0)):
        for search in searches:
            if rank < len(search):
                joined.setdefault(search[rank].id, search[rank])
    return list(joined.values())


def with_general(passages: list[Passage], general: list[Passage], k: int) -> list[Passage]:
    """The other way around: for a question about a major, the last places
    of the k are for the pages that are for everyone, such as the fees.
    general is their own search, without the name of the major."""
    kept = [p for p in general if not p.applies_to and not (p.heading and CODE.match(p.heading))]
    kept = kept[:GENERAL_PLACES]
    ids = {p.id for p in kept}
    others = [p for p in passages if p.id not in ids]
    cut = k - len(kept)
    return others[:cut] + kept + others[cut:]


def without_crowding(passages: list[Passage]) -> list[Passage]:
    """The 13 catalogs say similar things in similar words. When the question
    names no major, only the best few of their passages stay, so that they do
    not push out the page with the answer."""
    kept, majors = [], 0
    for passage in passages:
        if "major" in passage.applies_to:
            majors += 1
            if majors > MAX_OTHER_MAJORS:
                continue
        kept.append(passage)
    return kept

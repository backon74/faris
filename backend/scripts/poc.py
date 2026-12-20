"""The 20-question proof of concept (data/test_questions/practice.csv).

    python -m scripts.poc            # ask the running API, as a student would
    python -m scripts.poc --no-llm   # only the search steps, without Claude

The first form needs the backend on http://localhost:8000 (./dev.sh). It
saves every answer with its path and times in a CSV file. Read each answer,
write y or n in its "correct" column, then print the results table:

    python -m scripts.poc --summary ../data/test_questions/results.csv

--no-llm uses the question_en, topic and term_code columns in place of
Question Understanding and stops before the Answer Generator. It checks the
Fact Matcher, the Hybrid Retriever and the Evidence Gate, and needs
DATABASE_URL and the key for the embeddings.

Facts that are still drafts are never matched, so publish them first.
"""

import argparse
import asyncio
import csv
import json
import math
import re
import statistics
import sys
import time
from pathlib import Path

import httpx

from scripts.ingest import DATA, read_csv

QUESTIONS = DATA / "test_questions" / "practice.csv"
RESULTS = DATA / "test_questions" / "results.csv"
TYPES = {"en": "English", "ar": "Standard Arabic", "gulf": "Gulf Arabic", "mixed": "Mixed"}
COLUMNS = (
    "id", "type", "question", "expected_path", "path", "path_ok", "answer", "sources", "referral",
    "first_words_ms", "total_ms", "expected_answer", "correct",
)  # fmt: skip


def ask(client: httpx.Client, api: str, row: dict[str, str]) -> dict[str, object]:
    """One question, as a guest. The times are what the student waits."""
    body = {
        "question": row["question"],
        "conversation_id": None,
        "history": [],
        "ui_language": "en" if row["type"] == "en" else "ar",
    }
    started = time.monotonic()
    first = None
    final: dict = {}
    event = ""
    with client.stream("POST", f"{api}/chat", json=body) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if line.startswith("event: "):
                event = line[7:]
            elif line.startswith("data: "):
                if event in ("token", "final") and first is None:
                    first = time.monotonic() - started
                if event == "final":
                    final = json.loads(line[6:])
    total = time.monotonic() - started
    return {
        "path": final.get("path", "error"),
        "answer": " | ".join(filter(None, [final.get("headline"), final.get("answer")])),
        "sources": "; ".join(source["title"] for source in final.get("sources", [])),
        "referral": (final.get("referral") or {}).get("office", ""),
        "first_words_ms": round((first or total) * 1000),
        "total_ms": round(total * 1000),
    }


def run(api: str, out: Path) -> None:
    rows = []
    with httpx.Client(timeout=90) as client:
        for row in read_csv(QUESTIONS):
            result = row | ask(client, api, row)
            result["path_ok"] = "y" if result["path"] == row["expected_path"] else "n"
            result["correct"] = ""
            rows.append({column: result[column] for column in COLUMNS})
            print(f"{row['id']:>2} {result['path']:9} {result['total_ms']:>6} ms  {row['question']}")
    # utf-8-sig, so that Excel shows the Arabic.
    with out.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved {out}. Write y or n in the correct column, then run --summary.")


def percentile(values: list[int], share: float) -> int:
    return sorted(values)[max(0, math.ceil(len(values) * share) - 1)]


def summary(path: Path) -> None:
    with path.open(encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    if any(row["correct"] not in ("y", "n") for row in rows):
        sys.exit("Write y or n in the correct column of every row first.")
    print(f"{'Questions':18}{'Correct':>10}{'Right path':>12}")
    for key, name in [*TYPES.items(), (None, "All")]:
        group = [row for row in rows if key in (None, row["type"])]
        correct = sum(row["correct"] == "y" for row in group)
        paths = sum(row["path_ok"] == "y" for row in group)
        print(f"{name:18}{f'{correct} of {len(group)}':>10}{f'{paths} of {len(group)}':>12}")
    first = [int(row["first_words_ms"]) for row in rows]
    print(f"\nFirst words: median {statistics.median(first) / 1000:.1f} s", end=", ")
    print(f"90% within {percentile(first, 0.9) / 1000:.1f} s (target 3 s, NFR3)")


# -------------------------------------------------- Without Claude


def squeeze(text: str) -> str:
    return re.sub(r"\s+", " ", text).lower()


async def no_llm() -> None:
    from app.config import get_config
    from app.pipeline import evidence_gate
    from app.pipeline.answer import Pipeline, today
    from app.pipeline.understand import SessionDetails, Understanding
    from app.services.db import Database
    from app.services.embeddings import hosted_embedder
    from app.services.logging import LogEntry

    config = get_config()
    db = Database(config.database_url, config.database_role)
    await db.open()
    settings = await db.settings()
    embedder = hosted_embedder(
        config.deepinfra_api_key,
        config.cloudflare_account_id,
        config.cloudflare_api_token,
        settings["embedding_model"],
    )
    pipeline = Pipeline(db, embedder, None, None)
    urls = {source["id"]: source["url"] for source in read_csv(DATA / "sources" / "sources.csv")}
    async with db.connection() as connection:
        terms = await (await connection.execute("select * from public.terms order by starts_on")).fetchall()
        keys = {
            row["id"]: row["fact_key"]
            for row in await (await connection.execute("select id, fact_key from public.facts")).fetchall()
        }
    good = 0
    rows = read_csv(QUESTIONS)
    for row in rows:
        entry = LogEntry(question=row["question"])
        detail = ""
        if row["topic"] in evidence_gate.REFER_TOPICS:
            path, ok = "referral", row["expected_path"] == "referral"
        else:
            understanding = Understanding(
                language={"en": "en", "mixed": "mixed"}.get(row["type"], "ar"),
                question=row["question"],
                question_en=row["question_en"],
                topic=row["topic"],
                session_details=SessionDetails(
                    nationality=None, residency=None, major=None, year=None, is_commuter=None
                ),
                term_code=row["term_code"] or None,
                declined_field=None,
            )
            outcome = await pipeline.search_and_decide(
                understanding, {}, set(), terms, today(), settings, "en", entry
            )
            path = "referral" if outcome.refer else outcome.path
            ok = path == row["expected_path"]
            if path == "fact":
                detail = f"{keys[entry.fact_id]}: {outcome.headline}"
                ok = ok and keys[entry.fact_id] == row["expected_fact"]
            elif path == "rag":
                wanted = {urls[name] for name in row["expected_sources"].split("|") if name}
                place = next((i for i, p in enumerate(outcome.passages, 1) if p.url in wanted), None)
                found = [
                    i
                    for i, p in enumerate(outcome.passages, 1)
                    if any(squeeze(text) in squeeze(p.text_en) for text in row["evidence"].split("|") if text)
                ]
                detail = f"source at {place or 'none'}, evidence in {found or 'no passage'}"
                ok = ok and bool(found)
        good += ok
        score = "" if entry.top_score is None else f"{entry.top_score:.2f}"
        print(
            f"{row['id']:>2} {'ok ' if ok else 'BAD'} {row['type']:6}{row['expected_path']:9}{path:9}{score:6}{detail}"
        )
    print(f"\n{good} of {len(rows)} reach the right fact, evidence or referral")
    await db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://localhost:8000/api/v1")
    parser.add_argument("--out", type=Path, default=RESULTS)
    parser.add_argument("--no-llm", action="store_true", help="check only the search steps, without Claude")
    parser.add_argument("--summary", type=Path, metavar="CSV", help="print the results of a checked file")
    args = parser.parse_args()
    if args.summary:
        summary(args.summary)
    elif args.no_llm:
        asyncio.run(no_llm())
    else:
        run(args.api, args.out)


if __name__ == "__main__":
    main()

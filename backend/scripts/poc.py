"""Asks Faris the test questions and measures the answers.

    python -m scripts.poc                          # the 20 practice questions, as a student would ask
    python -m scripts.poc --questions fresh        # 40 questions that were never used to change Faris
    python -m scripts.poc --questions documents    # the 110 questions he was improved with
    python -m scripts.poc --questions documents --sample 30   # 30 of them, from every group
    python -m scripts.poc --questions documents --no-llm      # only the search steps, without Claude

All but the last need the backend on http://localhost:8000 (./dev.sh) and use
Claude credit: the script says about how much and asks first. They save every
answer with its path and times in a CSV file. Read each answer, write y or n
in its "correct" column, then print the results table:

    python -m scripts.poc --summary ../data/test_questions/results-fresh.csv

--no-llm uses the question_en, topic, programs and term_code columns in place
of Question Understanding and stops before the Answer Generator. It checks
the Fact Matcher, the Hybrid Retriever and the Evidence Gate, and needs
DATABASE_URL and the key for the embeddings. Because a person wrote
question_en, it does not measure how well the small model translates.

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

FOLDER = DATA / "test_questions"
DOLLARS = 0.03  # for one question, rounded up: about 6,000 tokens read and 600 written by the larger model
TYPES = {"en": "English", "ar": "Standard Arabic", "gulf": "Gulf Arabic", "mixed": "Mixed"}
COLUMNS = (
    "id", "group", "type", "history", "question", "expected_path", "path", "path_ok", "answer", "sources", "referral",
    "first_words_ms", "total_ms", "expected_answer", "correct",
)  # fmt: skip


def questions(name: str, sample: int = 0) -> list[dict[str, str]]:
    """The rows of a set. A sample takes from every group in turn."""
    rows = [
        {"group": "", "history": "", "programs": "", "needs_major": "", "split": "", **row}
        for row in read_csv(FOLDER / f"{name}.csv")
    ]
    if not sample or sample >= len(rows):
        return rows
    groups: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        groups.setdefault(row["group"] if row["type"] == "en" else row["type"], []).append(row)
    picked: list[dict[str, str]] = []
    while len(picked) < sample:
        for group in groups.values():
            if group and len(picked) < sample:
                picked.append(group.pop(0))
    return sorted(picked, key=rows.index)


def turns(history: str) -> list[dict[str, str]]:
    """ "question || answer" as POST /chat expects it."""
    parts = [part.strip() for part in history.split("||") if part.strip()]
    return [{"sender": "faris" if i % 2 else "student", "content": part} for i, part in enumerate(parts)]


def ask(client: httpx.Client, api: str, row: dict[str, str]) -> dict[str, object]:
    """One question, as a guest. The times are what the student waits."""
    body = {
        "question": row["question"],
        "conversation_id": None,
        "history": turns(row["history"]),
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


# "open": a question the documents answer only in part, so an answer and a referral are both fine.
# Light talk is logged like the replies, with path fact.
PATHS = {"open": {"rag", "referral"}, "chat": {"fact"}}


def run(api: str, out: Path, wanted: list[dict[str, str]], sure: bool) -> None:
    print(f"{len(wanted)} questions, about ${len(wanted) * DOLLARS:.2f} of Claude credit at most.")
    if not sure and input("Continue? y/n ").strip().lower() != "y":
        return
    rows = []
    with httpx.Client(timeout=120) as client:
        for row in wanted:
            result = row | ask(client, api, row)
            right = PATHS.get(row["expected_path"], {row["expected_path"]})
            result["path_ok"] = "y" if result["path"] in right else "n"
            result["correct"] = ""
            rows.append({column: result[column] for column in COLUMNS})
            print(f"{row['id']:>4} {result['path']:9} {result['total_ms']:>6} ms  {row['question']}")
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
    groups = [
        (("group", name), name.capitalize())
        for name in dict.fromkeys(row.get("group") for row in rows)
        if name
    ]
    types = [(("type", key), name) for key, name in TYPES.items() if any(row["type"] == key for row in rows)]
    for key, name in [*groups, *types, (None, "All")]:
        group = [row for row in rows if key is None or row[key[0]] == key[1]]
        correct = sum(row["correct"] == "y" for row in group)
        paths = sum(row["path_ok"] == "y" for row in group)
        print(f"{name:18}{f'{correct} of {len(group)}':>10}{f'{paths} of {len(group)}':>12}")
    first = [int(row["first_words_ms"]) for row in rows]
    print(f"\nFirst words: median {statistics.median(first) / 1000:.1f} s", end=", ")
    print(f"90% within {percentile(first, 0.9) / 1000:.1f} s (target 3 s, NFR3)")


# -------------------------------------------------- Without Claude


def squeeze(text: str) -> str:
    return re.sub(r"[\s*]+", " ", text).strip().lower()


def has_evidence(evidence: str, passages: list[str]) -> bool:
    """Alternatives are separated by |. The pieces of one alternative, joined
    by " & ", must stand in one passage, or after "all:" in the passages
    together (a list that fills several passages)."""
    texts = [squeeze(text) for text in passages]
    for alternative in evidence.split("|"):
        pieces = [squeeze(piece) for piece in alternative.removeprefix("all:").split(" & ")]
        if alternative.startswith("all:"):
            if all(any(piece in text for text in texts) for piece in pieces):
                return True
        elif any(all(piece in text for piece in pieces) for text in texts):
            return True
    return False


async def no_llm(wanted: list[dict[str, str]]) -> None:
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
    async with db.connection() as connection:
        terms = await (await connection.execute("select * from public.terms order by starts_on")).fetchall()
        keys = {
            row["id"]: row["fact_key"]
            for row in await (await connection.execute("select id, fact_key from public.facts")).fetchall()
        }
    counts: dict[str, list[int]] = {}
    for row in wanted:
        if row["expected_path"] in PATHS:
            continue  # these need Claude
        entry = LogEntry(question=row["question"])
        detail = ""
        if row["topic"] in evidence_gate.REFER_TOPICS:
            path, ok = "referral", row["expected_path"] == "referral"
        else:
            understanding = Understanding(
                language={"en": "en", "mixed": "mixed"}.get(row["type"], "ar"),
                question=row["question_en"] if row["history"] else row["question"],
                question_en=row["question_en"],
                topic=row["topic"],
                programs=[major for major in row["programs"].split("|") if major],
                needs_major=bool(row["needs_major"]),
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
                texts = [f"{p.title_en} {p.heading or ''} {p.text_en}" for p in outcome.passages]
                found = has_evidence(row["evidence"], texts)
                detail = f"{'evidence found' if found else 'NO EVIDENCE'}, first: {(outcome.passages[0].heading or '')[:60]}"
                ok = ok and found
        for key in ("All", row["split"] and f"split {row['split']}", row["group"], TYPES[row["type"]]):
            if key:
                count = counts.setdefault(key, [0, 0])
                count[0] += ok
                count[1] += 1
        score = "" if entry.top_score is None else f"{entry.top_score:.2f}"
        print(
            f"{row['id']:>4} {'ok ' if ok else 'BAD'} {row['type']:6}{row['expected_path']:9}{path:9}{score:6}{detail}"
        )
    print("\nQuestions that reach the right fact, evidence, follow-up question or referral:")
    for key, (good, total) in sorted(counts.items(), key=lambda item: -item[1][1]):
        print(f"  {key:18}{good:>4} of {total}")
    await db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://localhost:8000/api/v1")
    parser.add_argument("--out", type=Path, help="default: data/test_questions/results-<questions>.csv")
    parser.add_argument("--questions", default="practice", choices=("practice", "fresh", "documents"))
    parser.add_argument(
        "--sample", type=int, default=0, metavar="N", help="only N questions, from every group"
    )
    parser.add_argument("--yes", action="store_true", help="do not ask before using Claude credit")
    parser.add_argument("--no-llm", action="store_true", help="check only the search steps, without Claude")
    parser.add_argument("--summary", type=Path, metavar="CSV", help="print the results of a checked file")
    args = parser.parse_args()
    if args.summary:
        summary(args.summary)
        return
    wanted = questions(args.questions, args.sample)
    if args.no_llm:
        asyncio.run(no_llm(wanted))
    else:
        run(args.api, args.out or FOLDER / f"results-{args.questions}.csv", wanted, args.yes)


if __name__ == "__main__":
    main()

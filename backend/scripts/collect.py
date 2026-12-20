"""Fetches every source in data/sources/sources.csv and saves its text as
Markdown in data/sources/pages/<id>.md, for ingest.py to load.

The pages are not committed (the repository is public and they are AUBH's
text); run this script again to rebuild them. Each file starts with the URL
and the date it was fetched, which becomes the document's last_verified date.

    python -m scripts.collect            # every source
    python -m scripts.collect calendar   # only sources whose id contains "calendar"

There are four kinds of source:
- a web page, read with trafilatura;
- a PDF, whose headings are found by their size and weight;
- a program catalog, written from the checked tables in data/catalog;
- the course descriptions, joined with those tables (scripts/courses.py).

Template text, repeated blocks and the passages listed in
data/sources/cuts.csv (with the reason for each) are left out.
"""

import collections
import csv
import hashlib
import io
import json
import re
import sys
from datetime import date
from pathlib import Path

import httpx
import trafilatura
from pypdf import PdfReader

# data/ in the repository; /srv/data in the Docker image.
HERE = Path(__file__).resolve()
REPO = next((p for p in (HERE.parents[2], HERE.parents[1]) if (p / "data").exists()), HERE.parents[2])
SOURCES = REPO / "data" / "sources" / "sources.csv"
CUTS = REPO / "data" / "sources" / "cuts.csv"
PAGES = REPO / "data" / "sources" / "pages"
USER_AGENT = "FarisCollector/0.1 (AUBH capstone project)"

# Text of the website's template, not of AUBH.
TEMPLATE = re.compile(
    r"lorem ipsum|^home[A-Z]\w+|^testimonial name|^designation$|^click here|^b\.a\. in africana studies|payment (summary|options)|^aubh tuition & fees calculator",
    re.IGNORECASE,
)


# ------------------------------------------------------------ Web pages


def html_to_markdown(html: str, url: str) -> str:
    text = trafilatura.extract(
        html,
        url=url,
        output_format="markdown",
        include_tables=True,
        include_links=False,
        include_images=False,
        favor_recall=True,
    )
    if not text:
        raise ValueError("no main text found")
    return fill_merged_cells(text)


def fill_merged_cells(markdown: str) -> str:
    """A cell that spans several rows is only in the first one. The rows under
    it start with an empty cell: their empty cells get the value above."""
    lines: list[str] = []
    above: list[str] = []
    for line in markdown.splitlines():
        if not line.lstrip().startswith("|"):
            above = []
            lines.append(line)
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if above and len(cells) == len(above) and not cells[0] and any(cells):
            cells = [cell or up for cell, up in zip(cells, above, strict=True)]
            line = "| " + " | ".join(cells) + " |"
        above = cells
        lines.append(line)
    return "\n".join(lines)


# ----------------------------------------------------------------- PDFs


def pdf_lines(page) -> list[tuple[str, float, bool]]:
    """The lines of a page, each with its letter size and whether it is bold."""
    parts: list[tuple[str, float, bool]] = []

    def visit(text, cm, tm, font, size) -> None:
        if text:
            scale = abs(tm[0] * cm[0]) or abs(tm[1] * cm[1]) or 1
            bold = "bold" in str((font or {}).get("/BaseFont", "")).lower()
            parts.append((text, round(size * scale, 1), bold))

    page.extract_text(visitor_text=visit)
    lines: list[tuple[str, float, bool]] = []
    current: list[tuple[str, float, bool]] = []

    def flush() -> None:
        text = re.sub(r"\s+", " ", "".join(t for t, _, _ in current)).strip()
        if text:
            real = [(len(t.strip()), s, b) for t, s, b in current if t.strip()]
            weight = sum(n for n, _, _ in real)
            lines.append((text, max(real)[1], sum(n for n, _, b in real if b) > weight * 0.8))
        current.clear()

    for text, size, bold in parts:
        pieces = text.split("\n")
        for index, piece in enumerate(pieces):
            if index:
                flush()
            if piece:
                current.append((piece, size, bold))
    flush()
    return lines


NUMBERED = re.compile(r"^(\d+\.0 [A-Z][A-Z &,/-]+|\d+\.\d+ [A-Z][\w’ &,/()-]{3,60})$")
NOT_HEADING = re.compile(r"^[•✓\-–*(]|^Step \d|[.,;:]$|BHD|IBAN|\d{3}|www\.", re.IGNORECASE)


def heading_level(text: str, size: float, bold: bool, body: float) -> int:
    """0 for ordinary text. A policy numbers its headings, the others are bold."""
    if NUMBERED.match(text):
        return 2 if text.isupper() else 3
    if not bold or len(text) > 80 or NOT_HEADING.search(text) or not re.search(r"[A-Za-z]{3}", text):
        return 0
    if size < body * 1.35:
        return 3
    return 2 if len(text.split()) <= 9 else 0  # longer ones are the large first lines of a chapter


def pdf_to_markdown(data: bytes) -> str:
    """Lines that stand on most pages (the name of the document, page
    numbers) are left out."""
    pages = [pdf_lines(page) for page in PdfReader(io.BytesIO(data)).pages]
    sizes: collections.Counter = collections.Counter()
    seen: collections.Counter = collections.Counter()
    for page in pages:
        for text, size, _ in page:
            sizes[size] += len(text)
        seen.update({re.sub(r"\d+", "#", text) for text, _, _ in page})
    if not sizes:
        raise ValueError("the PDF has no text layer")
    body = sizes.most_common(1)[0][0]
    repeated = {text for text, count in seen.items() if count > max(2, len(pages) * 0.4)}
    out: list[str] = []
    previous = (0, 0.0)  # level and size of the heading just written, when nothing followed it
    for page in pages:
        for text, size, bold in page:
            if re.sub(r"\d+", "#", text) in repeated or re.fullmatch(r"[\d\s.|]+", text):
                continue
            level = heading_level(text, size, bold, body)
            if level and previous == (level, size) and not NUMBERED.match(text):
                if text.lower() not in out[-1].lower():
                    out[-1] += " " + text  # a heading on two lines
                continue
            if level:
                out += ["", "#" * level + " " + text]
            else:
                if previous[0]:
                    out.append("")
                out.append(text)
            previous = (level, size if level else 0.0)
    return "\n".join(out).strip()


def guide_to_markdown(data: bytes) -> str:
    """For short guides that are mostly tables: the text as it stands on the
    page, line by line, so that a row stays together."""
    pages = PdfReader(io.BytesIO(data)).pages
    bold = {text for page in pages for text, _, is_bold in pdf_lines(page) if is_bold}
    out: list[str] = []
    for page in pages:
        for raw in page.extract_text(extraction_mode="layout").splitlines():
            text = re.sub(r"\s+", " ", raw).strip()
            if not text or re.fullmatch(r"(HOW-TO GUIDE|Classter|American University of Bahrain|\d+)", text):
                continue
            if text in bold and not NOT_HEADING.search(text) and not re.search(r"\S\s{4,}\S", raw.strip()):
                out += ["", f"## {text}", ""]
            else:
                out.append(text)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


# -------------------------------------------------------------- Cleaning


def read_cuts(path: Path = CUTS) -> dict[str, list[str]]:
    cuts: dict[str, list[str]] = {}
    if path.exists():
        with path.open(encoding="utf-8") as file:
            for row in csv.DictReader(file):
                cuts.setdefault(row["source"], []).append(plain(row["starts_with"]))
    return cuts


def plain(text: str) -> str:
    return re.sub(r"^[-•]\s*", "", re.sub(r"[\s*#|\\_]+|-{3,}", " ", text).strip()).strip().lower()


def cut_sentence(block: str, start: str) -> str:
    """Leaves out one sentence of a longer block."""
    words = r"[\s*]+".join(re.escape(word) for word in start.split())
    return re.sub(rf"(^|\n)[-•\s]*{words}[^.]*\.[^\S\n]*", r"\1", block, flags=re.IGNORECASE).strip()


def clean(markdown: str, cuts: list[str] | None = None) -> str:
    """Leaves out template text, blocks that were there already, and the cuts.
    A cut that is a heading takes its whole section with it, unless it is
    written as "heading: ..."."""
    kept: list[str] = []
    seen: set[str] = set()
    used: set[str] = set()
    skip_level = 0
    for block in re.split(r"\n\s*\n", markdown):
        block = re.sub(r"</?u>|\\(?=[*_\-])", "", block).strip()
        block = re.sub(r"^(#+)\s+#+\s*", r"\1 ", block)  # "## ### Mission"
        text = plain(block)
        if not text:
            continue
        match = re.match(r"^(#+)\s", block)
        level = len(match.group(1)) if match else 0
        if skip_level and (not level or level > skip_level):
            continue
        skip_level = 0
        if level and f"heading: {text}" in (cuts or []):
            used.add(f"heading: {text}")
            continue
        cut = next((start for start in cuts or [] if text.startswith(start)), None)
        if cut is not None:
            used.add(cut)
            skip_level = level
            continue
        for start in cuts or []:
            if start in text:
                shorter = cut_sentence(block, start)
                if shorter != block:
                    used.add(start)
                    block, text = shorter, plain(shorter)
        if TEMPLATE.search(re.sub(r"^[#*\s]+", "", block)) or (not level and text in seen):
            continue
        if not level:
            seen.add(text)
        kept.append(block)
    unused = set(cuts or []) - used
    if unused:
        raise ValueError(f"cuts.csv names text that is no longer there: {sorted(unused)}")
    return "\n\n".join(kept)


def careers(markdown: str, name: str) -> str:
    """Program pages repeat the template of another program, so only two blocks
    are used: the careers and the graduation rules. The catalog has the rest."""
    out = []
    for start, heading in (
        ("Career Progression", f"# Careers after the {name}"),
        ("Undergraduate’s Graduation Requirements", f"# Graduation rules of the {name}"),
    ):
        match = re.search(
            rf"\*\*{start}\*\*\s*(.*?)(?=\n\s*\*\*[A-Z][^*\n]+\*\*\s*\n|\n#|\Z)", markdown, re.DOTALL
        )
        if match and match.group(1).strip():
            out += [heading, re.sub(r"\n\s*\n(?=\s*[-\d])", "\n", match.group(1).strip())]
    if not out:
        raise ValueError("no careers found on the program page")
    return "\n\n".join(out)


# ------------------------------------------------------------ One source


def build(source: dict[str, str], client: httpx.Client) -> tuple[str, dict]:
    """The Markdown of a source, and who it applies to (empty: everyone)."""
    from scripts import courses

    response = client.get(source["url"])
    response.raise_for_status()
    programs = {program["url"]: program for program in courses.programs()}
    program = programs.get(source["url"])
    if program:
        if program["sha256"] and hashlib.sha256(response.content).hexdigest() != program["sha256"]:
            raise ValueError(
                "AUBH changed this catalog. Run python -m scripts.catalog and check the difference"
            )
        return courses.program_markdown(program), {"major": [program["major"]]}
    if source["doc_type"] == "courses":
        return courses.courses_markdown(response.content), {}
    is_pdf = "pdf" in response.headers.get("content-type", "") or source["url"].lower().endswith(".pdf")
    if is_pdf:
        body = (guide_to_markdown if source["doc_type"] == "guide" else pdf_to_markdown)(response.content)
    else:
        body = html_to_markdown(response.text, source["url"])
    if source["doc_type"] == "program":
        major = source["id"].removeprefix("program-").replace("-", "_")
        program = next(p for p in programs.values() if p["major"] == major)
        return careers(body, program["short_name"]), {"major": [major]}
    return clean(body, read_cuts().get(source["id"])), {}


def collect(source: dict[str, str], client: httpx.Client) -> Path:
    body, applies_to = build(source, client)
    path = PAGES / f"{source['id']}.md"
    path.write_text(
        f"---\nurl: {source['url']}\nfetched: {date.today().isoformat()}\n"
        f"applies_to: {json.dumps(applies_to)}\n---\n\n{body.strip()}\n",
        encoding="utf-8",
    )
    return path


def main(filters: list[str]) -> int:
    PAGES.mkdir(parents=True, exist_ok=True)
    with SOURCES.open(encoding="utf-8") as file:
        sources = [row for row in csv.DictReader(file) if not filters or any(f in row["id"] for f in filters)]
    failed = 0
    with httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=120) as client:
        for source in sources:
            try:
                path = collect(source, client)
                print(f"saved   {source['id']}: {len(path.read_text(encoding='utf-8').split())} words")
            except (httpx.HTTPError, ValueError) as error:
                failed += 1
                print(f"FAILED  {source['id']}: {error}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

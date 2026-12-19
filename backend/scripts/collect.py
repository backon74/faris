"""Fetches every source in data/sources/sources.csv and saves its text as
Markdown in data/sources/pages/<id>.md, for ingest.py to load.

The pages are not committed (the repository is public and they are AUBH's
text); run this script again to rebuild them. Each file starts with the URL
and the date it was fetched, which becomes the document's last_verified date.

    python -m scripts.collect            # every source
    python -m scripts.collect calendar   # only sources whose id contains "calendar"
"""

import csv
import io
import sys
from datetime import date
from pathlib import Path

import httpx
import trafilatura
from pypdf import PdfReader

REPO = Path(__file__).resolve().parents[2]
SOURCES = REPO / "data" / "sources" / "sources.csv"
PAGES = REPO / "data" / "sources" / "pages"
USER_AGENT = "FarisCollector/0.1 (AUBH capstone project)"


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
    return text


SECTION_PAGE_WORDS = 15


def pdf_to_markdown(data: bytes) -> str:
    """A page with only a few words (a section cover such as "TUITION & FEES")
    becomes the heading of the pages after it."""
    reader = PdfReader(io.BytesIO(data))
    parts = []
    for page in reader.pages:
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        if len(text.split()) < SECTION_PAGE_WORDS:
            parts.append("# " + " ".join(text.split()))
        else:
            parts.append(text)
    if not parts:
        raise ValueError("the PDF has no text layer")
    return "\n\n".join(parts)


def collect(source: dict[str, str], client: httpx.Client) -> Path:
    response = client.get(source["url"])
    response.raise_for_status()
    is_pdf = "pdf" in response.headers.get("content-type", "") or source["url"].lower().endswith(".pdf")
    body = pdf_to_markdown(response.content) if is_pdf else html_to_markdown(response.text, source["url"])
    path = PAGES / f"{source['id']}.md"
    path.write_text(
        f"---\nurl: {source['url']}\nfetched: {date.today().isoformat()}\n---\n\n{body.strip()}\n",
        encoding="utf-8",
    )
    return path


def main(filters: list[str]) -> int:
    PAGES.mkdir(parents=True, exist_ok=True)
    with SOURCES.open(encoding="utf-8") as file:
        sources = [row for row in csv.DictReader(file) if not filters or any(f in row["id"] for f in filters)]
    failed = 0
    with httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=60) as client:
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

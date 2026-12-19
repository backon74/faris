"""Splits a saved source page (Markdown) into passages.

A passage stays under one heading and holds whole paragraphs, up to
MAX_WORDS. A paragraph or table longer than that is split by sentence or by
row. Short pieces are merged with the one before under the same heading.
"""

import re
from dataclasses import dataclass

MAX_WORDS = 300
MIN_WORDS = 40

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
SENTENCE_END = re.compile(r"(?<=[.!?؟])\s+")


@dataclass(frozen=True)
class Chunk:
    heading: str | None
    text: str


def words(text: str) -> int:
    return len(text.split())


def _blocks(markdown: str) -> list[tuple[str | None, str]]:
    """Paragraphs (or tables) with the heading they sit under."""
    blocks: list[tuple[str | None, str]] = []
    heading: str | None = None
    lines: list[str] = []

    def flush() -> None:
        text = "\n".join(lines).strip()
        if text:
            blocks.append((heading, text))
        lines.clear()

    for line in markdown.splitlines():
        match = HEADING.match(line)
        if match:
            flush()
            heading = match.group(2).strip() or heading
        elif not line.strip():
            flush()
        else:
            lines.append(line.rstrip())
    flush()
    return blocks


def _split_long(text: str) -> list[str]:
    """Splits a block longer than MAX_WORDS by table row or by sentence."""
    if words(text) <= MAX_WORDS:
        return [text]
    is_table = all(line.lstrip().startswith("|") for line in text.splitlines())
    parts = text.splitlines() if is_table else SENTENCE_END.split(text)
    pieces: list[str] = []
    current: list[str] = []
    for part in parts:
        if current and words(" ".join(current + [part])) > MAX_WORDS:
            pieces.append(("\n" if is_table else " ").join(current))
            current = []
        current.append(part)
    if current:
        pieces.append(("\n" if is_table else " ").join(current))
    # Text without sentence ends (PDF lists) is cut by word count.
    return [cut for piece in pieces for cut in _cut_by_words(piece)]


def _cut_by_words(text: str) -> list[str]:
    if words(text) <= MAX_WORDS:
        return [text]
    tokens = text.split()
    return [" ".join(tokens[start : start + MAX_WORDS]) for start in range(0, len(tokens), MAX_WORDS)]


def chunk_markdown(markdown: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    for heading, block in _blocks(markdown):
        for piece in _split_long(block):
            last = chunks[-1] if chunks else None
            fits = last is not None and words(last.text) + words(piece) <= MAX_WORDS
            if last and last.heading == heading and fits:
                chunks[-1] = Chunk(heading, f"{last.text}\n\n{piece}")
            else:
                chunks.append(Chunk(heading, piece))
    # A very short last piece under a heading joins the passage before it.
    merged: list[Chunk] = []
    for chunk in chunks:
        if merged and merged[-1].heading == chunk.heading and words(chunk.text) < MIN_WORDS:
            merged[-1] = Chunk(chunk.heading, f"{merged[-1].text}\n\n{chunk.text}")
        else:
            merged.append(chunk)
    return merged

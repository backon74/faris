"""Splits a saved source page (Markdown) into passages.

A passage stays under one heading and holds whole paragraphs, up to
MAX_WORDS. Its heading names the section it is in as well ("Attendance
Policy: Excused Absence"), because the words of the section are often not
repeated in the text. A longer paragraph is split by sentence, and a longer
list or table by line, with the first line of the table repeated. Short
sections that follow each other under the same heading are kept together, and
a page that fits in one passage is not split.
"""

import re
from dataclasses import dataclass

MAX_WORDS = 300
MAX_LIST_WORDS = 380  # a list or table is one idea, so it is only cut when it is much longer
MIN_WORDS = 40

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
SENTENCE_END = re.compile(r"(?<=[.!?؟])\s+")
LIST_LINE = re.compile(r"^\s*([-*•✓|]|\d+[.)])\s*")


@dataclass(frozen=True)
class Chunk:
    heading: str | None
    text: str


@dataclass(frozen=True)
class Block:
    path: tuple[str, ...]  # the headings above it, at most the last two
    text: str


def words(text: str) -> int:
    return len(text.split())


def _blocks(markdown: str) -> list[Block]:
    """Paragraphs, lists and tables with the headings they sit under."""
    blocks: list[Block] = []
    open_headings: list[tuple[int, str]] = []
    waiting: str | None = None  # a heading with no text of its own so far
    lines: list[str] = []

    def flush() -> None:
        nonlocal waiting
        text = "\n".join(lines).strip()
        if text:
            path = tuple(dict.fromkeys(name for _, name in open_headings))[-2:]
            blocks.append(Block(path, text))
            waiting = None
        lines.clear()

    for line in markdown.splitlines():
        match = HEADING.match(line)
        if match:
            flush()
            level, name = len(match.group(1)), re.sub(r"\*\*", "", match.group(2)).strip()
            if not name:
                continue
            while open_headings and open_headings[-1][0] >= level:
                closed = open_headings.pop()
                if closed[1] == waiting and closed[0] == level:
                    lines.append(closed[1])  # nothing followed it, so it is text (a row of a table)
            open_headings.append((level, name))
            waiting = name
        elif not line.strip():
            flush()
        else:
            lines.append(line.rstrip())
    flush()
    return blocks


def _split_long(text: str) -> list[str]:
    """Splits a block longer than MAX_WORDS by line (lists, tables) or by sentence."""
    if words(text) <= MAX_WORDS:
        return [text]
    lines = text.splitlines()
    by_line = sum(bool(LIST_LINE.match(line)) for line in lines) >= len(lines) * 0.6
    if by_line and words(text) <= MAX_LIST_WORDS:
        return [text]
    is_table = all(line.lstrip().startswith("|") for line in lines)
    head = "\n".join(lines[:2]) if is_table and len(lines) > 2 else ""
    parts = lines if by_line else SENTENCE_END.split(text)
    glue = "\n" if by_line else " "
    pieces: list[str] = []
    current: list[str] = []
    for part in parts:
        if current and words(glue.join([*current, part])) > MAX_WORDS:
            pieces.append(glue.join(current))
            current = [head] if head else []
        current.append(part)
    if current:
        pieces.append(glue.join(current))
    # Text without sentence ends (PDF lists) is cut by word count.
    return [cut for piece in pieces for cut in _cut_by_words(piece)]


def _cut_by_words(text: str) -> list[str]:
    if words(text) <= MAX_WORDS:
        return [text]
    tokens = text.split()
    return [" ".join(tokens[start : start + MAX_WORDS]) for start in range(0, len(tokens), MAX_WORDS)]


def _name(path: tuple[str, ...]) -> str | None:
    return ": ".join(path) or None


def chunk_markdown(markdown: str) -> list[Chunk]:
    sections: list[Block] = []
    for block in _blocks(markdown):
        for piece in _split_long(block.text):
            last = sections[-1] if sections else None
            if last and last.path == block.path and words(last.text) + words(piece) <= MAX_WORDS:
                sections[-1] = Block(last.path, f"{last.text}\n\n{piece}")
            else:
                sections.append(Block(block.path, piece))
    # A very short section joins its neighbor under the same parent, with its own heading as a line.
    merged: list[Block] = []
    for section in sections:
        last = merged[-1] if merged else None
        fits = last is not None and words(last.text) + words(section.text) <= MAX_WORDS
        short = last is not None and min(words(last.text), words(section.text)) < MIN_WORDS
        if last and fits and short and last.path == section.path:
            merged[-1] = Block(last.path, f"{last.text}\n\n{section.text}")
        elif last and fits and short and len(section.path) == 2 and last.path[:1] == section.path[:1]:
            before = f"{last.path[1]}\n{last.text}" if len(last.path) == 2 else last.text
            merged[-1] = Block(section.path[:1], f"{before}\n\n{section.path[1]}\n{section.text}")
        else:
            merged.append(section)
    # A short page stays whole, so that a list over several headings, such as the ways to pay, is complete.
    one_title = len(merged) > 1 and len({s.path[:1] for s in merged}) == 1
    if one_title and sum(words(s.text) for s in merged) <= MAX_WORDS:
        parts = [f"{s.path[1]}\n{s.text}" if len(s.path) == 2 else s.text for s in merged]
        merged = [Block(merged[0].path[:1], "\n\n".join(parts))]
    # The cover of a chapter ("OFFICE OF / THE REGISTRAR") says nothing.
    return [Chunk(_name(s.path), s.text) for s in merged if words(s.text) >= 4 or not s.text.isupper()]

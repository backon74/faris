"""Citation Checker (design contract, Section 6, step 7).

Runs on each line (a sentence or a list line) before it is streamed. Every
line must cite, and every cited passage must be in the passage set. Markers are always [P<n>].
"""

import re

MARKER = re.compile(r"\[P(\d+)\]")
BARE_MARKER = re.compile(r"\[\d+\]")


def only_introduces(line: str) -> bool:
    """ "You can also pay by:" says nothing that needs a source. Such a line is
    left out, so it does not stop a good answer."""
    return not MARKER.search(line) and line.rstrip("* ").endswith(":")


def check(sentence: str, passage_count: int) -> bool:
    cited = [int(n) for n in MARKER.findall(sentence)]
    if not cited or BARE_MARKER.search(sentence):
        return False
    return all(1 <= n <= passage_count for n in cited)


def cited_in_order(answer: str) -> list[int]:
    """Passage numbers in the order their markers first appear."""
    seen: list[int] = []
    for n in (int(n) for n in MARKER.findall(answer)):
        if n not in seen:
            seen.append(n)
    return seen

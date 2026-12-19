"""Citation Checker (design contract, Section 6, step 7).

Runs on each sentence before it is streamed. Every sentence must cite, and
every cited passage must be in the passage set. Markers are always [P<n>].
"""

import re

MARKER = re.compile(r"\[P(\d+)\]")
BARE_MARKER = re.compile(r"\[\d+\]")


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

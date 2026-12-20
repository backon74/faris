"""Citation Checker (design contract, Section 6, step 7).

Runs on each line (a sentence or a list line) before it is streamed. A line
with facts must cite, every cited passage must be in the passage set, and the
course codes, amounts and email addresses in it must stand in a passage it
cites. Markers are always [P<n>].

Two kinds of line may stand without a source, because they say nothing about
AUBH: a friendly word or the offer of a next step, marked [chat] by the
Answer Generator, and what the documents do not say, marked [gap] or
[office]. They are checked too (free_line), and the mark is never shown.
"""

import re
from typing import Literal

MARKER = re.compile(r"\[P(\d+)\]")
BARE_MARKER = re.compile(r"\[\d+\]")
FREE = re.compile(r"\s*\[(chat|gap|office)\]\s*", re.IGNORECASE)
Kind = Literal["chat", "gap", "office"]

CODE = re.compile(r"\b([A-Z]{4}) ?(\d{3}[A-Z]?)\b")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
AMOUNT = re.compile(r"(?:BHD|BD)\s*([\d,]+(?:\.\d+)?)|([\d,]+(?:\.\d+)?)\s*(?:BHD|BD\b|دينار|د\.ب)")
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٬٫", "0123456789,.")

# A phone number, an IBAN or an account number, also with spaces or hyphens in it.
LONG_NUMBER = re.compile(r"\b(?:[A-Z]{2})?\d{2,}(?:[ -]?[A-Z]{4})?(?:[ -]?\d{2,}){1,}\b")
DATE_OR_YEARS = re.compile(
    r"\b(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{4}|\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|20\d\d ?[-–] ?20\d\d)\b"
)
NOT_FOUND = re.compile(r"(?:- )?(?:I couldn['’]t find|I could not find|لم أجد)\b", re.IGNORECASE)

MAX_FREE_LINES = 2
MAX_FREE_WORDS = 30
# Words that make a claim about AUBH out of a friendly line.
CLAIM = re.compile(
    r"\b(must|required?|deadline|costs?|fees?|free of charge|guaranteed?|allowed|prohibited|eligible)\b"
    r"|يجب|موعد|رسوم|مجان|ممنوع|مسموح",
    re.IGNORECASE,
)


def _long_numbers(line: str) -> list[str]:
    """Phone and account numbers: at least 8 digits, and not a date or two years."""
    plain = DATE_OR_YEARS.sub(" ", MARKER.sub("", line).translate(ARABIC_DIGITS))
    numbers = (re.sub(r"[ -]", "", number) for number in LONG_NUMBER.findall(plain))
    return [number for number in numbers if sum(c.isdigit() for c in number) >= 8]


def only_introduces(line: str) -> bool:
    """ "You can also pay by:" says nothing that needs a source. Such a line is
    left out, so it does not stop a good answer."""
    return not MARKER.search(line) and line.rstrip("* ").endswith(":")


def check(sentence: str, passage_count: int) -> bool:
    cited = [int(n) for n in MARKER.findall(sentence)]
    if not cited or BARE_MARKER.search(sentence):
        return False
    return all(1 <= n <= passage_count for n in cited)


def _values(text: str) -> tuple[set[str], set[str], set[str]]:
    text = text.translate(ARABIC_DIGITS)
    amounts = {(a or b).replace(",", "").removesuffix(".00") for a, b in AMOUNT.findall(text)}
    return {f"{a} {b}" for a, b in CODE.findall(text)}, {e.lower() for e in EMAIL.findall(text)}, amounts


def supported(line: str, passages: list[str]) -> bool:
    """True when every course code, amount, email address, phone and account
    number of the line is in one of the passages it cites. It cannot tell whether the sentence itself
    says the same as the passage: that is measured in the evaluation (NFR2)."""
    cited = "\n".join(passages[int(n) - 1] for n in MARKER.findall(line))
    codes, emails, amounts = _values(line)
    if not codes <= _values(cited)[0] or not emails <= _values(cited)[1]:
        return False
    joined = re.sub(r"[\s*-]", "", cited)
    if any(number not in joined for number in _long_numbers(line)):
        return False
    numbers = set(re.findall(r"\d+(?:\.\d+)?", cited.replace(",", "")))
    return all(amount in numbers for amount in amounts)


def free_kind(line: str) -> Kind | None:
    if MARKER.search(line):
        return None
    match = FREE.search(line)
    if match:
        return match.group(1).lower()  # type: ignore[return-value]
    return "gap" if NOT_FOUND.match(line) else None  # the mark was forgotten


def free_line(line: str) -> str | None:
    """The line without its mark, or None when it says something that needs a
    source."""
    kind = free_kind(line)
    text = FREE.sub(" ", line).strip().removeprefix("- ")
    plain = text.translate(ARABIC_DIGITS)
    without_years = re.sub(r"\b20\d\d(?:[-–]20\d\d)?\b", "", plain) if kind != "chat" else plain
    if not text or len(text.split()) > MAX_FREE_WORDS or "**" in text or "://" in text:
        return None
    if EMAIL.search(plain) or AMOUNT.search(plain) or (kind == "chat" and CLAIM.search(plain)):
        return None
    # A gap may repeat the course the student asked about; the number of a chat line has no source.
    if re.search(r"\d", CODE.sub("", without_years) if kind != "chat" else without_years):
        return None
    return text


def cited_in_order(answer: str) -> list[int]:
    """Passage numbers in the order their markers first appear."""
    seen: list[int] = []
    for n in (int(n) for n in MARKER.findall(answer)):
        if n not in seen:
            seen.append(n)
    return seen

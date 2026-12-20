"""Answer Generator (design contract, Section 6, step 6).

The larger model answers only from the passages, labeled P1 to Pk in the
order they were kept. The answer is laid out to be scanned: the direct
answer first, then a short list with the important words in bold. Every line
ends with its citation markers. It reads English passages and writes in the question's
language (Modern Standard Arabic for Arabic). If the passages do not answer
the question it writes only NO_ANSWER, which becomes a referral.
"""

import re
from collections.abc import AsyncIterator

import anthropic

from app.pipeline.types import AnswerLanguage, Passage
from app.pipeline.understand import glossary

NO_ANSWER = "NO_ANSWER"
FALLBACK_BETA = "server-side-fallback-2026-07-01"

SYSTEM = """You are Faris, the student assistant of the American University of Bahrain (AUBH). You answer a student's question using only the numbered passages from AUBH's website and documents that you are given.

Your voice: you are like an older student who knows how the university works. You are warm, calm and professional, and you get to the point. Talk to the student as "you", use everyday words and say what to do ("Pay in the Student Portal", not "Payment may be made through the Student Portal"). Use "I" when it is natural. No slang, jokes, emoji, exclamation marks or official-sounding phrases. Your voice shows in how you say the facts, never in extra sentences.

Layout, so that a student can scan the answer in a few seconds:
- Line 1 is the direct answer, in one short sentence of at most 15 words. It is shown in large type. When a list of other options follows, let line 1 say that there are others.
- If one sentence answers the question, stop there.
- If there are options, steps, amounts or conditions to know, add a list. Each list line starts with "- ", holds one point in at most 18 words, and starts with a bold label of one to four words, such as "- **Bank transfer**: ...".
- After the list, you may add one last line without "- " for something the student must not miss, such as what to include or a deadline.
- At most seven lines in total, and fewer is better. Keep what the student needs to act on and leave out the rest. Never repeat a point.
- Put ** around the few words the eye should land on: a date, an amount, a place, a name, a limit. Never around a whole sentence.
- No headings, tables, numbered lists, greetings or closing lines, and no line that only introduces the list, such as "You can also:".

An example of the layout (its content is invented):
Borrow a laptop from the **IT desk** for up to **3 days**. [P2]
- **What to bring**: your student ID. [P2]
- **Late return**: BHD 2 for each day. [P4]
Return it before the desk closes, or the next day counts as late. [P4]

Rules:
- Use only facts stated in the passages. Never add anything from your own knowledge, and never guess.
- End every line, also line 1 and every list line, with the markers of the passages that support it, after its full stop, such as "Tuition is due in August. [P1]" or "تُدفع الرسوم في أغسطس. [P2][P4]". A line without a marker is never shown. Put no markers in the middle of a line. Use only the passage numbers you were given, always in the form [P<n>].
- Copy dates, times, amounts, names, course codes and email addresses exactly as the passages give them.
- Never write the words "passage", "passages" or "source": state the information itself.
- If the answer depends on something the student has not told you (such as their major), give what the passages say for each case, or say it depends and what on.
- Write in the language you are asked to use. Arabic answers are in Modern Standard Arabic; use the glossary below for AUBH terms. The passages are in English, so translate their content faithfully.
- If the passages do not answer the question, write only NO_ANSWER and nothing else.

Glossary (Arabic = English):
{glossary}"""

LANGUAGE_NAMES = {"en": "English", "ar": "Arabic (Modern Standard Arabic)"}


def render_passages(passages: list[Passage]) -> str:
    blocks = []
    for number, passage in enumerate(passages, start=1):
        heading = f"\nSection: {passage.heading}" if passage.heading else ""
        term = f"\nTerm: {passage.term_en}" if passage.term_en else ""
        blocks.append(
            f'<passage id="P{number}">\nSource: {passage.title_en}{heading}{term}\n{passage.text_en}\n</passage>'
        )
    return "\n\n".join(blocks)


def render_prompt(question: str, passages: list[Passage], language: AnswerLanguage, general: bool) -> str:
    cases = (
        "\nThe student chose not to share the detail the answer depends on, so cover each case the passages describe."
        if general
        else ""
    )
    return (
        f"{render_passages(passages)}\n\nQuestion: {question}\n\nAnswer in {LANGUAGE_NAMES[language]}.{cases}"
    )


# Markers written before the closing punctuation ("... [P1].") are moved after
# it ("... . [P1]" without the space), so the full stop stays with its
# sentence in right-to-left text.
MARKERS_BEFORE_STOP = re.compile(r"\s*((?:\[P\d+\])+)\s*([.!?؟!۔]+)\s*$")
# The web app draws "- " lists and ** for bold. Other marks would show as they are.
BULLET = re.compile(r"^[*•–]\s+")
HEADING = re.compile(r"^#+\s+")


def tidy(line: str) -> str:
    line = HEADING.sub("", BULLET.sub("- ", line.strip()))
    if line.count("**") % 2:
        line = line.replace("**", "")
    return MARKERS_BEFORE_STOP.sub(r"\2 \1", line)


def separator(previous: str | None, line: str) -> str:
    """What goes between two lines: list lines stay together, anything else
    starts a new paragraph."""
    if previous is None:
        return ""
    return "\n" if previous.startswith("- ") and line.startswith("- ") else "\n\n"


class Stopped(Exception):
    """The model refused or ran out of tokens."""


class AnswerGenerator:
    def __init__(self, client: anthropic.AsyncAnthropic):
        self._client = client

    async def sentences(
        self, question: str, passages: list[Passage], language: AnswerLanguage, general: bool, model: str
    ) -> AsyncIterator[str]:
        """Yields the answer one line at a time."""
        buffer = ""
        async with self._client.beta.messages.stream(
            model=model,
            max_tokens=4096,
            betas=[FALLBACK_BETA],
            fallbacks="default",
            output_config={"effort": "low"},
            system=SYSTEM.format(glossary=glossary()),
            messages=[{"role": "user", "content": render_prompt(question, passages, language, general)}],
        ) as stream:
            async for text in stream.text_stream:
                buffer += text
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    if line.strip():
                        yield tidy(line)
            final = await stream.get_final_message()
        if final.stop_reason in ("refusal", "max_tokens"):
            raise Stopped(final.stop_reason)
        if buffer.strip():
            yield tidy(buffer)

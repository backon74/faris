"""Answer Generator (design contract, Section 6, step 6).

The larger model answers only from the passages, labeled P1 to Pk in the
order they were kept, one sentence per line, each ending with its
citation markers. It reads English passages and writes in the question's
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

Rules:
- Use only facts stated in the passages. Never add anything from your own knowledge, and never guess.
- Write each sentence on its own line, one sentence per line. End every sentence with the markers of the passages that support it, after its full stop, such as "Tuition is due in August. [P1]" or "تُدفع الرسوم في أغسطس. [P2][P4]". Every sentence needs at least one marker. Use only the passage numbers you were given, always in the form [P<n>].
- Copy dates, times, amounts, names, course codes and email addresses exactly as the passages give them.
- Speak to the student directly as Faris. Never write the words "passage", "passages" or "source": state the information itself.
- If the answer depends on something the student has not told you (such as their major), give what the passages say for each case, or say it depends and what on.
- Keep the answer short: one to four sentences, the direct answer first. No headings, lists, greetings or closing lines.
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


def tidy(line: str) -> str:
    return MARKERS_BEFORE_STOP.sub(r"\2 \1", line.strip())


class Stopped(Exception):
    """The model refused or ran out of tokens."""


class AnswerGenerator:
    def __init__(self, client: anthropic.AsyncAnthropic):
        self._client = client

    async def sentences(
        self, question: str, passages: list[Passage], language: AnswerLanguage, general: bool, model: str
    ) -> AsyncIterator[str]:
        """Yields the answer one line (one sentence) at a time."""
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

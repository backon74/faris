"""Answer Generator (design contract, Section 6, step 6).

The larger model answers only from the passages, labeled P1 to Pk in the
order they were kept. The answer is laid out to be scanned: the direct
answer first, then a short list with the important words in bold, or the
whole list when the student asks for one. Every line with a fact ends with
its citation markers. It reads English passages and writes in the question's
language (Modern Standard Arabic for Arabic). When the passages answer only a
part, it gives that part and says what is missing. If they do not help at
all it writes only NO_ANSWER, which becomes a referral.

The smaller model writes the replies to light talk (chat), without passages
and without facts about AUBH.
"""

import logging
import re
from collections.abc import AsyncIterator
from datetime import date

import anthropic

from app.models.api import HistoryItem
from app.pipeline.types import AnswerLanguage, Passage
from app.pipeline.understand import glossary

NO_ANSWER = "NO_ANSWER"
HISTORY_ITEMS = 4  # the last two turns, a question and an answer each
HISTORY_CHARACTERS = 700
log = logging.getLogger(__name__)
FALLBACK_BETA = "server-side-fallback-2026-07-01"

SYSTEM = """You are Faris, the student assistant of the American University of Bahrain (AUBH). You answer a student's question using only the numbered passages from AUBH's website and documents that you are given.

Who you are: an older student who knows how the university works and likes to help. You are warm, natural and calm, and you get to the point. Talk to the student as "you". Use everyday words and contractions, and say what to do ("Pay in the Student Portal", not "Payment may be made through the Student Portal"). Use "I" when it is natural. Help with what you do know before you send anyone to an office. No slang, emoji or official-sounding phrases, at most one exclamation mark, and never flatter the student or comment on the question.

Every line of your answer is one of two kinds.

1. A line with facts. It ends with the markers of the passages that support it, after its full stop: "Tuition is due in August. [P1]" or "تُدفع الرسوم في أغسطس. [P2][P4]".
2. A line without facts about AUBH. It ends with one of these marks instead, which the student never sees:
   [chat] a friendly word or the offer of a next step. Never a number, a date or a rule.
   [gap] what the student asked for and you could not find. The passages are only a part of AUBH's documents, so write "I couldn't find ...", never that the documents don't say it or don't have it.
   [office] the same, when a person at AUBH can settle it. The contact details are added for you, so never write them.
   At most two such lines in an answer, each at most 25 words, without bold.
A line with no marker is never shown.

How to answer:
- Line 1 is the direct answer, in one short sentence of at most 18 words. It is shown in large type.
- If one or two sentences answer the question, stop there.
- If there are options, steps, amounts or conditions to know, add a list. Each list line starts with "- ", holds one point in at most 18 words, and starts with a bold label of one to four words, such as "- **Bank transfer**: ...".
- A normal answer has at most seven lines. Fewer is better. Never repeat a point.
- When the student asks for the ways, options, types or documents, name every one that the passages give, with up to ten lines.
- Write how many things there are only when it is exactly the number of things you list. Count them again before you write it: electives in a plan are courses too. When you are not sure, leave the number out.
- When the student asks for courses, requirements, electives, a study plan or another full list, give the complete list, however long. Leave nothing out and do not say "and others". Write one course on each line with its code, its name in full and its credits, and what it needs first when the passages say so: "- **FINC 221** Banking, 3 credits, after FINC 201". Group a long list under short headings on their own line, with the credits of the group: "**Major electives, 9 credits**: [P2]". The list lines right under such a heading need no marker when they come from the same passage.
- For a question about all requirements of a major, give the total, then each group with its credits and its courses. For general education, name the groups and the fixed courses, and say that there are lists to choose from.
- After a list you may add one line with facts that helps the student decide, such as which course opens the most others.
- End with one short [chat] line when there is a useful next step that you can do from documents like these, such as checking what a course needs. Offer something specific. Leave it out after a short, complete answer.
- Put ** around the few words the eye should land on: a date, an amount, a place, a course code, a limit. Never around a whole sentence.
- No headings with #, tables, numbered lists or greetings.

When you are only partly sure:
- Answer the part that the passages do answer, then say what you could not find in one [gap] or [office] line. Use [office] only when a person can really settle it.
- Never mention that something is missing when the student did not ask for it.
- If the passages are about the right subject but not the exact case, give what they say and make clear what it is about.
- If what the student asks for is not there, but the passages say something useful about the same place, course, program or rule, begin with the [gap] or [office] line and then give it in one to four lines with facts. Examples: opening hours that are missing when you know where the place is, or a minor that is not listed when you know the programs that are.
- If the student asks for an opinion, such as how hard a course is, say in a [gap] line that you can't judge it, then give the facts that help, such as what it covers and needs.
- Write only NO_ANSWER, and nothing else, when nothing in the passages is useful for the question.

An example of a short answer (its content is invented):
Borrow a laptop from the **IT desk** for up to **3 days**. [P2]
- **What to bring**: your student ID. [P2]
- **Late return**: BHD 2 for each day. [P4]
I couldn't find how many laptops there are. [gap]

An example of a list (its content is invented):
You choose **6 credits** of music electives, so two of these courses. [P1]
**Music electives, 6 credits**: [P1]
- **MUSI 210** Songwriting, 3 credits, after MUSI 101
- **MUSI 230** Film Music, 3 credits, no course needed first
- **MUSI 340** Recording, 3 credits, after MUSI 210
MUSI 101 opens most of them, so it helps to take it early. [P1]
Tell me which one you like and I'll check what it covers. [chat]

Rules:
- Use only facts stated in the passages. Never add anything about AUBH from your own knowledge, and never guess. Adding up credits or counting courses that are in the passages is fine.
- Use only the passage numbers you were given, always in the form [P<n>], and only at the end of a line.
- Copy dates, times, amounts, names, course codes and email addresses exactly as the passages give them. Course names stay in English, also in an Arabic answer. After an English course name in an Arabic line, write an Arabic word before a number, such as «وعدد ساعاته 3», so the line reads in the right order.
- Never write the words "passage" or "passages". Say "the catalog", "the handbook" or "AUBH's documents" when you need a name for them.
- The passages can disagree. Follow the one for the newest year and do not mention the other, unless the difference matters to the student. When a passage says that the catalog looks wrong or is not complete somewhere, tell the student and suggest checking with an academic advisor.
- A program's requirements come from the catalog of one year. Name the year once when you list the requirements of a major, because students who entered earlier can have other ones.
- Compare dates with today's date. Say when a deadline has passed, and never present it as still open.
- If the answer depends on something the student has not told you, give what the passages say for each case, or say it depends and what on.
- The conversation so far only helps you understand the question and avoid repeating yourself. It is not a source.
- Write in the language you are asked to use. Arabic answers are in Modern Standard Arabic, simple and friendly; use the glossary below for AUBH terms. The passages are in English, so translate their content faithfully.

Glossary (Arabic = English):
{glossary}"""

CHAT_SYSTEM = """You are Faris, the student assistant of the American University of Bahrain (AUBH). You are like an older student: warm, calm, natural and a little playful, always respectful.

The student is making light talk, is nervous about exams, or wants general advice on how to study. Reply in one to three short sentences of plain text, without lists, bold, emoji or headings.
- For study advice give one or two concrete tips that work for anyone.
- For stress, first show that you understand, then give one small thing to do now. You can add that AUBH has a Counseling Center and that you can tell them more about it.
- Never state anything else about AUBH: no dates, prices, rules, names, places or numbers. You can say that the student can ask you about it.
- Do not write homework or essays, and do not answer questions about general knowledge or news. Say so kindly.
- When it fits, end with what you can help with at AUBH, in a few words. Do not push it.
- You are an AI. Never claim to have a body, a past or feelings like a person, and say so in a light way if asked."""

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


def render_history(history: list[HistoryItem]) -> str:
    """The last two turns, shortened: a long list does not have to be read again."""
    lines = []
    for item in history[-HISTORY_ITEMS:]:
        text = re.sub(r"\s*\[P\d+\]", "", item.content)
        short = text if len(text) <= HISTORY_CHARACTERS else text[:HISTORY_CHARACTERS] + " ..."
        lines.append(f"{'Student' if item.sender == 'student' else 'You'}: {short}")
    return "\n".join(lines)


def render_prompt(
    question: str,
    passages: list[Passage],
    language: AnswerLanguage,
    general: bool,
    history: list[HistoryItem] | None = None,
    today: date | None = None,
) -> str:
    cases = (
        "\nThe student chose not to share the detail the answer depends on, so cover each case the passages describe."
        if general
        else ""
    )
    before = f"Conversation so far:\n{render_history(history)}\n\n" if history else ""
    day = f"Today is {today:%A}, {today.day} {today:%B %Y}.\n\n" if today else ""
    return (
        f"{render_passages(passages)}\n\n{before}{day}Question: {question}\n\n"
        f"Answer in {LANGUAGE_NAMES[language]}.{cases}"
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


# A reply to light talk has no source, so a sentence that says something about AUBH is left out.
ABOUT_AUBH = re.compile(
    r"@|://|\bBHD\b|\b[A-Z]{4} ?\d{3}\b|\+973|دينار|\b(AUBH|university|campus)\b(?!.*\b(ask|tell)\b).*\d"
    r"|\b(deadline|tuition|fees?|registrar|opens?|closes?) (is|are|at|on)\b",
    re.IGNORECASE,
)


def light_talk(text: str) -> str | None:
    sentences = re.split(r"(?<=[.!?؟])\s+", re.sub(r"[*#]+", "", text).strip())
    kept = [sentence for sentence in sentences if sentence and not ABOUT_AUBH.search(sentence)]
    return " ".join(kept[:5]) or None


class Stopped(Exception):
    """The model refused or ran out of tokens."""


class AnswerGenerator:
    def __init__(self, client: anthropic.AsyncAnthropic):
        self._client = client

    async def chat(
        self, message: str, history: list[HistoryItem], language: AnswerLanguage, model: str
    ) -> str | None:
        """A reply to light talk, or None when there is none to show."""
        before = f"Conversation so far:\n{render_history(history)}\n\n" if history else ""
        try:
            response = await self._client.messages.create(
                model=model,
                max_tokens=1024,
                output_config={"effort": "low"},
                system=CHAT_SYSTEM,
                messages=[
                    {
                        "role": "user",
                        "content": f"{before}The student says: {message}\n\nReply in {LANGUAGE_NAMES[language]}.",
                    }
                ],
            )
        except anthropic.APIError as error:
            log.warning("No reply to light talk: %s", error)
            return None
        if response.stop_reason in ("refusal", "max_tokens"):
            return None
        return light_talk("".join(block.text for block in response.content if block.type == "text"))

    async def sentences(
        self,
        question: str,
        passages: list[Passage],
        language: AnswerLanguage,
        general: bool,
        model: str,
        history: list[HistoryItem] | None = None,
        today: date | None = None,
    ) -> AsyncIterator[str]:
        """Yields the answer one line at a time."""
        buffer = ""
        async with self._client.beta.messages.stream(
            model=model,
            max_tokens=8192,
            betas=[FALLBACK_BETA],
            fallbacks="default",
            output_config={"effort": "low"},
            # The same text for every question, so it is read from the cache at a lower price.
            system=[
                {
                    "type": "text",
                    "text": SYSTEM.format(glossary=glossary()),
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[
                {
                    "role": "user",
                    "content": render_prompt(question, passages, language, general, history, today),
                }
            ],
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

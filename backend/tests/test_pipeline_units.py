from datetime import date
from uuid import uuid4

from app.pipeline import citation_checker, evidence_gate, fact_matcher, referral, retriever
from app.pipeline.types import FactCandidate, Passage
from app.pipeline.understand import heuristic
from app.services.logging import scrub


def test_every_sentence_must_cite_a_passage_in_the_set():
    assert citation_checker.check("Tuition is due in August. [P1]", 3)
    assert citation_checker.check("يمكنك الدفع عبر الإنترنت. [P2][P3]", 3)
    assert not citation_checker.check("Tuition is due in August.", 3)
    assert not citation_checker.check("Tuition is due in August. [P4]", 3)
    assert not citation_checker.check("Tuition is due in August. [P0]", 3)
    assert not citation_checker.check("Tuition is due [1]. [P1]", 3)


def test_sources_follow_the_first_appearance_of_markers():
    assert citation_checker.cited_in_order("A. [P3] B. [P1][P3] C. [P2]") == [3, 1, 2]


def test_the_gate_refers_out_of_scope_topics_first():
    assert evidence_gate.decide("visa", ["residency"], set(), 0.9, 0.55).action == "referral"


def test_the_gate_asks_once_for_a_missing_field_then_answers_for_every_case():
    assert evidence_gate.decide("university", ["residency"], set(), 0.9, 0.55) == evidence_gate.GateDecision(
        "followup", field="residency"
    )
    decision = evidence_gate.decide("university", ["residency"], {"residency"}, 0.9, 0.55)
    assert decision.action == "answer" and decision.general


def test_the_gate_refers_when_the_evidence_is_weak():
    assert evidence_gate.decide("university", [], set(), 0.5, 0.55).action == "referral"
    assert evidence_gate.decide("university", [], set(), None, 0.55).action == "referral"
    assert evidence_gate.decide("university", [], set(), 0.6, 0.55).action == "answer"


def candidate(key, score, term=None, event=None):
    return FactCandidate(uuid4(), key, term, event, score)


def test_a_fact_needs_the_threshold_and_the_margin():
    today = date(2026, 12, 19)
    assert fact_matcher.decide([candidate("a", 0.74)], today, "FA26", 0.75, 0.05).best is None
    assert (
        fact_matcher.decide([candidate("a", 0.9), candidate("b", 0.87)], today, "FA26", 0.75, 0.05).best
        is None
    )
    assert (
        fact_matcher.decide(
            [candidate("a", 0.9), candidate("b", 0.8)], today, "FA26", 0.75, 0.05
        ).best.fact_key
        == "a"
    )


def test_the_same_fact_in_two_terms_counts_once_and_picks_the_next_date():
    today = date(2026, 12, 19)
    fall = candidate("add_drop_end", 0.95, "FA26", date(2026, 9, 20))
    spring = candidate("add_drop_end", 0.93, "SP27", date(2027, 1, 31))
    result = fact_matcher.decide([fall, spring], today, "FA26", 0.75, 0.05)
    assert result.best.term_code == "SP27"
    assert result.best.similarity == 0.95


def test_without_dates_the_current_term_wins():
    today = date(2026, 12, 19)
    fall, spring = candidate("hours", 0.9, "FA26"), candidate("hours", 0.92, "SP27")
    assert fact_matcher.decide([fall, spring], today, "FA26", 0.75, 0.05).best.term_code == "FA26"


def test_scrub_removes_contact_details_but_keeps_dates():
    text = "I am 950101234, mail me at a.b@x.com or +973 3312 3456. Is 2027-01-24 the start?"
    assert scrub(text) == "I am [removed], mail me at [removed] or [removed]. Is 2027-01-24 the start?"


def test_asked_fields_reads_the_followup_questions_in_either_language():
    assert referral.asked_fields(["Hello", referral.FOLLOWUPS["major"]["ar"]]) == {"major"}


def test_the_heuristic_detects_the_language():
    assert heuristic("When is add/drop?").language == "en"
    assert heuristic("متى الحذف والإضافة؟").language == "ar"
    assert heuristic("متى add/drop؟").language == "mixed"


def test_markers_move_after_the_full_stop():
    from app.pipeline.generator import tidy

    assert tidy("يجب أن يتضمن كل دفع الرقم الجامعي [P2].") == "يجب أن يتضمن كل دفع الرقم الجامعي. [P2]"
    assert tidy("Pay online [P1][P3]. ") == "Pay online. [P1][P3]"
    assert tidy("Pay online. [P1]") == "Pay online. [P1]"
    assert tidy("هل تقيم في البحرين [P1]؟") == "هل تقيم في البحرين؟ [P1]"


def test_marks_the_web_app_cannot_draw_are_cleaned():
    from app.pipeline.generator import tidy

    assert tidy("* **Cash**: at the bank. [P1]") == "- **Cash**: at the bank. [P1]"
    assert tidy("• Cash. [P1]") == "- Cash. [P1]"
    assert tidy("## Pay online. [P1]") == "Pay online. [P1]"
    assert tidy("Pay by **card. [P1]") == "Pay by card. [P1]"
    assert tidy("**BHD 220** for each credit. [P1]") == "**BHD 220** for each credit. [P1]"


def test_only_a_line_without_a_source_that_ends_with_a_colon_introduces():
    assert citation_checker.only_introduces("You can also pay by:")
    assert citation_checker.only_introduces("**Other ways:**")
    assert not citation_checker.only_introduces("You can also pay by: [P1]")
    assert not citation_checker.only_introduces("Tuition is BHD 220.")


def test_every_topic_is_searched_answered_or_referred():
    from typing import get_args

    from app.pipeline.replies import REPLIES
    from app.pipeline.understand import Topic

    assert set(get_args(Topic)) == {"university", "chat"} | set(REPLIES) | evidence_gate.REFER_TOPICS
    assert evidence_gate.REFER_TOPICS | {"unsure"} == set(referral.REASONS)
    for texts in (*REPLIES.values(), *referral.REASONS.values()):
        assert set(texts) == {"en", "ar"}


def test_a_referral_names_the_office_unless_it_is_the_main_contact():
    office = {"name_en": "Registrar’s Office", "name_ar": "مكتب التسجيل"}
    assert referral.referral_sentence("unsure", office, "en").endswith("**Registrar’s Office**.")
    assert referral.referral_sentence("unsure", office, "ar").endswith("**مكتب التسجيل**.")
    main = {"name_en": referral.MAIN_CONTACT, "name_ar": "التواصل العام مع الجامعة"}
    assert "main contact" not in referral.referral_sentence("visa", main, "en")


def test_a_line_must_not_name_a_course_amount_or_email_that_is_not_in_its_passage():
    passages = [
        "FINC 231 Managerial Finance (3 credits). Prerequisites: FINC 201",
        "Tuition is BHD 3,400. Write to studentfinance@aubh.edu.bh",
    ]
    assert citation_checker.supported("FINC 231 needs FINC 201. [P1]", passages)
    assert not citation_checker.supported("FINC 231 needs FINC 311. [P1]", passages)
    assert not citation_checker.supported("FINC 231 needs FINC 201. [P2]", passages)
    assert citation_checker.supported("You pay **BHD 3400** each semester. [P2]", passages)
    assert citation_checker.supported("تدفع ٣٬٤٠٠ دينار. [P2]", passages)
    assert not citation_checker.supported("You pay BHD 3,500 each semester. [P2]", passages)
    assert not citation_checker.supported("Write to finance@aubh.edu.bh. [P2]", passages)


def test_a_friendly_line_is_shown_without_its_mark():
    line = "Tell me which one you like and I'll check what it needs. [chat]"
    assert citation_checker.free_kind(line) == "chat"
    assert citation_checker.free_line(line) == "Tell me which one you like and I'll check what it needs."
    assert citation_checker.free_kind("Pay online. [P1]") is None


def test_a_friendly_line_cannot_carry_a_claim():
    for line in (
        "You have 3 weeks left. [chat]",
        "The deadline is soon. [chat]",
        "You must ask your advisor. [chat]",
        "It costs BHD 50. [gap]",
        "Write to registrar@aubh.edu.bh. [office]",
        "I can't see who teaches it, but it needs 60 credits. [gap]",
        "**Good luck** with it. [chat]",
        "يجب أن تدفع الرسوم الآن. [chat]",
    ):
        assert citation_checker.free_line(line) is None, line


def test_a_gap_may_name_the_year_and_the_course():
    for line in (
        "The catalog doesn't say which electives run in Spring 2027. [office]",
        "AUBH's documents don't say who teaches COSC 372. [gap]",
    ):
        assert citation_checker.free_line(line) == line.rsplit(" [", 1)[0]


def test_course_codes_are_read_as_students_write_them():
    from app.pipeline.retriever import course_codes

    assert course_codes("What do I need before finc231?", "prereq for FINC 231 or BIOL-101L") == [
        "FINC 231",
        "BIOL 101L",
    ]
    assert course_codes("I need 120 credits in Spring 2027") == []


def test_two_searches_take_turns_after_the_named_course():
    from app.pipeline.retriever import join
    from app.pipeline.types import Passage

    def passage(name):
        return Passage(name, name, "", {}, "", "", "", date(2026, 12, 19), None, None, None, 0.0, 0.0)

    a, b, c, d = map(passage, "abcd")
    assert [p.heading for p in join([d], [[a, b], [c, a]])] == ["d", "a", "c", "b"]


def test_light_talk_says_nothing_about_aubh():
    from app.pipeline.generator import light_talk

    assert light_talk("Take a breath. You've got this!") == "Take a breath. You've got this!"
    assert light_talk("Try 25 minutes of work, then a short break.") is not None
    assert light_talk("Finals start soon. The deadline is on Sunday.") == "Finals start soon."
    assert light_talk("Tuition is BHD 220 per credit.") is None


def test_the_history_is_shortened_and_has_no_markers():
    from app.models.api import HistoryItem
    from app.pipeline.generator import render_history

    text = render_history(
        [
            HistoryItem(sender="student", content="Electives?"),
            HistoryItem(sender="faris", content="Nine credits. [P1][P2]" + "x" * 2000),
        ]
    )
    assert text.startswith("Student: Electives?\nYou: Nine credits.")
    assert "[P1]" not in text and len(text) < 800


def test_the_major_codes_are_the_same_everywhere():
    """The profile form, Question Understanding and the catalogs use one list."""
    import csv
    from typing import get_args

    from app.pipeline.understand import Major
    from scripts.collect import REPO

    with (REPO / "data" / "catalog" / "programs.csv").open(encoding="utf-8") as file:
        majors = {row["major"] for row in csv.DictReader(file)}
    assert majors | {"human_resources", "other"} == set(get_args(Major))


def test_only_a_question_about_time_gets_a_fact_with_a_date():
    """ "Can I take a semester off?" was answered with the first day of classes."""
    for question in (
        "When are finals?",
        "Is it too late to drop a course?",
        "متى الحذف والإضافة؟",
        "لين متى أقدر أنسحب؟",
    ):
        assert fact_matcher.about_time(question), question
    for question in (
        "Can I take a semester off?",
        "How long can I take to finish my degree?",
        "How do I withdraw from a course?",
        "كيف أنسحب من مقرر؟",
    ):
        assert not fact_matcher.about_time(question), question


def test_a_question_about_a_major_keeps_places_for_the_pages_for_everyone():
    def passage(name: str, major: str | None):
        return Passage(
            id=name, heading=name, text_en="", applies_to={"major": [major]} if major else {}, title_en="",
            title_ar="", url="", last_verified=None, term_en=None, term_ar=None, office_id=None, rrf_score=0,
            dense_similarity=0,
        )  # fmt: skip

    catalog = [passage(f"Catalog {n}", "finance") for n in range(8)]
    fees, gpa = passage("Fees", None), passage("GPA", None)
    kept = retriever.with_general([*catalog, gpa], [fees, gpa], 5)[:5]
    assert kept == [*catalog[:3], fees, gpa]
    # And the other way around: no major named, so the catalogs get three places at most.
    assert retriever.without_crowding([*catalog, fees]) == [*catalog[:3], fees]


def test_a_line_that_says_what_is_missing_needs_no_mark():
    line = "I couldn’t find a minor in Finance."
    assert citation_checker.free_kind(line) == "gap"
    assert citation_checker.free_line(line) == line
    assert citation_checker.free_kind("لم أجد تخصصًا فرعيًا في المالية.") == "gap"
    assert citation_checker.free_kind("There is no minor in Finance.") is None
    assert citation_checker.free_line("I couldn't find it, but it costs BHD 50.") is None


def test_the_pages_for_everyone_are_searched_without_the_major():
    assert (
        retriever.without_major("How much does the BBA in Finance program cost?")
        == "How much does program cost?"
    )
    assert retriever.without_major("What is the late payment fee?") == "What is the late payment fee?"


def test_phone_and_account_numbers_must_be_in_the_cited_passage():
    passages = [
        "IBAN: BH30KHCB00200500492001. Call +973 7797-7005. The catalog of 2026-2027, 10-12 March, 8 to 12."
    ]
    for good in (
        "Use IBAN **BH30KHCB00200500492001**. [P1]",
        "Call **+973 7797 7005**. [P1]",
        "From the 2026-2027 catalog, on 10-12 March. [P1]",
    ):
        assert citation_checker.supported(good, passages), good
    assert not citation_checker.supported("Use IBAN BH30KHCB00200500492007. [P1]", passages)
    assert not citation_checker.supported("Call +973 7797-7006. [P1]", passages)

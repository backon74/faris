from datetime import date
from uuid import uuid4

from app.pipeline import citation_checker, evidence_gate, fact_matcher, referral
from app.pipeline.types import FactCandidate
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

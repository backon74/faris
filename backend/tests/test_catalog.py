"""The course tables in data/catalog, and the passages written from them."""

import re

import pytest

from scripts import courses
from scripts.catalog import check, check_plan, tidy_prerequisites
from scripts.chunking import MAX_LIST_WORDS, chunk_markdown, words
from scripts.collect import careers, clean, fill_merged_cells

PROGRAMS = courses.programs()
# What the catalogs themselves have wrong or count in another way.
KNOWN = {
    "Mathematics requirements says 6, courses add up to 9",  # MATH 130 or MATH 131
    "computer_science diploma: Remedial courses says 0, courses add up to 6",
}


def passages(major: str):
    program = next(p for p in PROGRAMS if p["major"] == major)
    return {chunk.heading: chunk.text for chunk in chunk_markdown(courses.program_markdown(program))}


@pytest.mark.parametrize("major", [p["major"] for p in PROGRAMS])
def test_the_credits_of_every_program_add_up(major):
    rows = [row for row in courses._read("curriculum.csv") if row["major"] == major]
    assert rows
    assert [p for p in check(major, rows) if not any(known in p for known in KNOWN)] == []


def test_the_study_plans_add_up():
    wrong = []
    for program in PROGRAMS:
        rows = [row for row in courses._read("study_plans.csv") if row["major"] == program["major"]]
        total = {
            row["track"]: int(row["group_credits"])
            for row in courses._read("curriculum.csv")
            if row["major"] == program["major"] and row["group"] == "Program total" and row["group_credits"]
        }
        wrong += [
            p
            for p in check_plan(program["major"], [{**r, "printed_total": ""} for r in rows], total)
            if "adds up" in p
        ]
    # Both are so in the catalog.
    assert wrong == [
        "civil_engineering diploma plan: adds up to 72, the program is 75",
        "multimedia_design standard plan: adds up to 119, the program is 125",
    ]


def test_a_course_has_one_number_of_credits():
    credits: dict[str, set[str]] = {}
    for row in courses.curriculum():
        if row["code"]:
            credits.setdefault(row["code"], set()).add(row["credits"])
    assert {code: values for code, values in credits.items() if len(values) > 1} == {}


def test_every_prerequisite_is_a_course():
    known = set(courses.titles())
    # Codes of older catalogs that the tables still name.
    older = {"MATH 099", "MATH 151", "MATH 152"}
    missing = {
        code
        for row in courses.curriculum()
        for code in re.findall(r"[A-Z]{4} \d{3}[A-Z]?", row["prerequisites"])
        if code not in known
    }
    assert missing <= older, missing - older


def test_the_electives_of_a_program_are_in_one_passage():
    text = passages("finance")["BBA in Finance: electives (major electives and professional electives)"]
    for code in ("FINC 371", "FINC 410", "FINC 412", "FINC 414", "FINC 451", "FINC 461", "BUSN 410"):
        assert code in text
    assert "Major electives: 9 credits" in text and "Professional electives: 6 credits" in text


def test_every_passage_names_its_program_and_is_short_enough():
    for program in PROGRAMS:
        for heading, text in passages(program["major"]).items():
            assert (
                heading.startswith(program["short_name"]) and program["catalog_year"] in text.split("\n")[0]
            )
            assert words(text) <= MAX_LIST_WORDS


def test_wrong_prerequisites_are_not_repeated():
    """Page 74 of the catalog says that Composition I needs Principles of Management."""
    text = passages("multimedia_design")["BA in Multimedia Design: general education requirements"]
    assert "ENGL 101 Composition I (3 credits)\n" in text
    assert "academic advisor" in text


def test_prerequisites_are_written_the_same_way():
    assert tidy_prerequisites("co-requisite of CHEM 101L") == "co-requisite CHEM 101L"
    assert tidy_prerequisites("MATH 115or MATH 153") == "MATH 115 or MATH 153"
    assert (
        tidy_prerequisites("PHYS 101L,MATH153,co-requisite: PHYS102L")
        == "PHYS 101L,MATH 153, co-requisite PHYS 102L"
    )


def test_template_text_repeated_blocks_and_cuts_are_left_out():
    page = """# Scholarships

Contrary to popular belief, Lorem Ipsum is not simply random text.

Apply online.

## Old dates

The deadline was in 2025.

## Documents

Apply online.

- Transcript
"""
    assert clean(page, ["old dates"]) == "# Scholarships\n\nApply online.\n\n## Documents\n\n- Transcript"


def test_a_cut_that_matches_nothing_is_an_error():
    """So a list of cuts cannot go out of date without anybody noticing."""
    with pytest.raises(ValueError, match="no longer there"):
        clean("# Fees\n\nBHD 220.", ["the old price"])


def test_cells_that_span_rows_are_filled():
    table = (
        "| College | Program | Fee |\n|---|---|---|\n| Business | Finance | 28,000 |\n|  | Management |  |"
    )
    assert fill_merged_cells(table).splitlines()[-1] == "| Business | Management | 28,000 |"


def test_only_the_careers_of_a_program_page_are_used():
    page = """# Finance

Digital marketing is now the driving force behind many businesses.

**Career Progression**

- Investment analyst
- Portfolio Manager

**Learning Progression**

More study."""
    text = careers(page, "BBA in Finance")
    assert "Investment analyst" in text and "marketing" not in text and "More study" not in text


def test_each_row_of_the_fee_table_is_a_passage_of_its_major():
    page = """| College | Program | Semester Fees | Total Program Fees |
|---|---|---|---|
| College of Business & Management | Bachelor of Business Administration in Digital Marketing & Social Media | **Fall:** BHD 3,400 **Spring:** BHD 3,400 **Total Per Year:** BHD 6,800 | BHD 28,000 |

| Fees | Amount (BHD) |
|---|---|
| Learning Resources Fee - College of Business & Administration | 100 |
"""
    ((major, heading, text),) = courses.fee_passages(page)
    assert major == "digital_marketing"
    assert heading == "Tuition fees and cost of the BBA in Digital Marketing and Social Media"
    for line in ("- Fall: BHD 3,400", "- Total Per Year: BHD 6,800", "- Total program fees: BHD 28,000"):
        assert line in text
    assert "Learning Resources Fee of the college: BHD 100" in text
    assert courses.fee_passages("No table here.") == []

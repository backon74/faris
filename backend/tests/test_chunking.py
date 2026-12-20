from scripts.chunking import MAX_WORDS, chunk_markdown, words

LONG = " ".join(f"word{n}" for n in range(50)) + "."


def test_paragraphs_under_one_heading_are_kept_together():
    chunks = chunk_markdown(f"# Payment\n\nPay online.\n\n{LONG}\n\n# Refunds\n\nRefunds take a week.")
    assert [(chunk.heading, chunk.text) for chunk in chunks] == [
        ("Payment", f"Pay online.\n\n{LONG}"),
        ("Refunds", "Refunds take a week."),
    ]


def test_a_heading_names_the_section_it_is_in():
    chunks = chunk_markdown(f"# Attendance\n\n{LONG}\n\n## Excused Absence\n\n{LONG * 4} Again.")
    assert [chunk.heading for chunk in chunks] == ["Attendance", "Attendance: Excused Absence"]


def test_short_sections_of_one_chapter_share_a_passage_and_keep_their_names():
    chunks = chunk_markdown(
        "# Grades\n\n## Honors\n\nA GPA of 3.75.\n\n## Repeating\n\nThe highest grade counts."
    )
    assert [(chunk.heading, chunk.text) for chunk in chunks] == [
        ("Grades", "Honors\nA GPA of 3.75.\n\nRepeating\nThe highest grade counts.")
    ]


def test_a_heading_without_text_is_not_lost():
    """A row of a table in a PDF can look like a heading."""
    text = chunk_markdown("# Fees\n\n## Business: 100\n\n## Engineering: 200\n\nFor each semester.")[0].text
    assert "Business: 100" in text


def test_text_before_the_first_heading_has_no_heading():
    assert chunk_markdown("Welcome to AUBH.\n\n# Fees\n\nBHD 150.")[0].heading is None


def test_long_paragraphs_are_split_by_sentence_under_the_limit():
    paragraph = " ".join(f"Sentence number {n} says something about tuition." for n in range(120))
    chunks = chunk_markdown(f"# Tuition\n\n{paragraph}")
    assert len(chunks) > 1
    assert all(words(chunk.text) <= MAX_WORDS for chunk in chunks)
    assert all(chunk.heading == "Tuition" for chunk in chunks)
    assert " ".join(chunk.text for chunk in chunks) == paragraph


def test_long_tables_are_split_by_row():
    rows = "\n".join(
        f"| Event {n} | {n} January 2027 with a few more words to fill the row |" for n in range(80)
    )
    chunks = chunk_markdown(f"# Calendar\n\n| Event | Date |\n|---|---|\n{rows}")
    assert len(chunks) > 1
    assert all(line.startswith("|") for chunk in chunks for line in chunk.text.splitlines())
    assert all(chunk.text.startswith("| Event | Date |") for chunk in chunks)


def test_long_lists_are_split_by_line():
    lines = "\n".join(
        f"- FINC {n} A course with a name (3 credits). Prerequisites: FINC 201" for n in range(300, 340)
    )
    chunks = chunk_markdown(f"# BBA in Finance: electives\n\n{lines}")
    assert len(chunks) > 1
    assert all(line.startswith("- FINC") for chunk in chunks for line in chunk.text.splitlines())


def test_a_short_last_piece_joins_the_passage_before():
    long = " ".join(["word"] * (MAX_WORDS - 5))
    chunks = chunk_markdown(f"# Rules\n\n{long}\n\nOne more line.")
    assert len(chunks) == 1
    assert chunks[0].text.endswith("One more line.")


def test_text_without_sentence_ends_is_cut_by_word_count():
    chunks = chunk_markdown("# List\n\n" + " ".join(f"item{n}" for n in range(700)))
    assert [words(chunk.text) for chunk in chunks] == [300, 300, 100]

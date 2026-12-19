from scripts.chunking import MAX_WORDS, chunk_markdown, words


def test_paragraphs_under_one_heading_are_kept_together():
    chunks = chunk_markdown(
        "# Payment\n\nPay online.\n\nOr pay by bank transfer.\n\n## Refunds\n\nRefunds take a week."
    )
    assert [(chunk.heading, chunk.text) for chunk in chunks] == [
        ("Payment", "Pay online.\n\nOr pay by bank transfer."),
        ("Refunds", "Refunds take a week."),
    ]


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


def test_a_short_last_piece_joins_the_passage_before():
    long = " ".join(["word"] * (MAX_WORDS - 5))
    chunks = chunk_markdown(f"# Rules\n\n{long}\n\nOne more line.")
    assert len(chunks) == 1
    assert chunks[0].text.endswith("One more line.")


def test_text_without_sentence_ends_is_cut_by_word_count():
    chunks = chunk_markdown("# List\n\n" + " ".join(f"item{n}" for n in range(700)))
    assert [words(chunk.text) for chunk in chunks] == [300, 300, 100]

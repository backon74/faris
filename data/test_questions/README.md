# Test questions

| File | Questions | Use |
|---|---|---|
| `practice.csv` | 20 | The Semester 1 proof of concept |
| `documents.csv` | 131 | Written from AUBH's documents: requirements, electives, prerequisites, follow-ups, fees, rules. Used to improve Faris, so a good score here is expected |
| `fresh.csv` | 40 | Written after the work on `documents.csv` and run once. The honest number |

## Search results without Claude, 20 December 2026

Questions whose answer is in the passages that the Answer Generator gets:

| Set | 8 documents, old search | 67 documents, old search | 67 documents, new search |
|---|---|---|---|
| `documents.csv` (100 that need a search) | 31 | 40 | 99 |
| `fresh.csv` (40) | 10 | not run | 37 |
| `practice.csv` (20) | 15 | not run | 20 |

Later, 21 questions about one major and a page for everyone were added to `documents.csv`, such as the fees of each program. Before the change that came with them, the search found 114 of the 121 that were counted then. Now it finds 116 of 119 (two of them turned out to have no answer in AUBH's documents).

After the first run, two of the three questions that `fresh.csv` missed were fixed, so it now gives 39 and is no longer new. The English form and the major of each question were written by a person, so these numbers do not measure Question Understanding, the answers or the Arabic. Those need Claude: `python -m scripts.poc --questions fresh`.

In `documents.csv`, `split` is `tune` for the questions that settings were chosen on and `check` for the rest. The failures of both were read while the search was improved.

## Answers with Claude, 20 December 2026

All 40 questions of `fresh.csv` and all 20 of `practice.csv` were asked with the real models and the live database, and each answer was read against the documents.

| | First run | After the fixes |
|---|---|---|
| Right path (fact, answer or referral) | 60 of 60 | 60 of 60 |
| Main answer right | 58 of 60 | 60 of 60 |
| Nothing to correct in the whole answer | 53 of 60 | 57 of 60 |

The first run is the honest one, because the fixes were made from its mistakes: two wrong counts, incomplete lists, and "the documents don't say" about things that they do say. First words came after 3.6 seconds (median) from a laptop in Bahrain in the second run. The target is 3 seconds (NFR3), so this is not met yet.

## The practice set

`practice.csv` holds the 20 questions of the Semester 1 proof of concept. They are used to check the pipeline and to tune thresholds. The 150 locked questions of the final evaluation (Semester 2) will be a separate file, never used for tuning.

| Type | Questions |
|---|---|
| `en` English | 10 |
| `ar` Modern Standard Arabic | 4 |
| `gulf` Gulf dialect | 4 |
| `mixed` Arabic and English together | 2 |

Three questions (15%) must be referred: 9, 10 and 18. None of the questions is copied word for word from `data/facts/question_forms.csv`.

| Column | Meaning |
|---|---|
| `question_en`, `topic`, `programs`, `needs_major`, `term_code` | What Question Understanding should give. Used only by `--no-llm` |
| `history` | Earlier turns of the conversation, separated by `\|\|` |
| `expected_path` | `fact`, `rag`, `followup` or `referral`. `open`: the documents answer only a part, so `rag` and `referral` are both fine. `chat`: light talk |
| `expected_fact` | The `fact_key` that answers the question |
| `expected_sources` | Ids in `data/sources/sources.csv`, separated by `\|` |
| `evidence` | Text that a retrieved passage must contain to support the answer; alternatives are separated by `\|`. ` & ` joins pieces that must stand in one passage, and `all:` pieces that may be in several |
| `expected_answer` | What a correct answer says. Read on aubh.edu.bh on 20 December 2026 |

Run a set with `python -m scripts.poc --questions practice|fresh|documents` (see `backend/README.md`).

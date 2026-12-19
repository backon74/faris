# Test questions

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
| `question_en`, `topic`, `term_code` | What Question Understanding should give. Used only by `--no-llm` |
| `expected_path` | `fact`, `rag` or `referral` |
| `expected_fact` | The `fact_key` that answers the question |
| `expected_sources` | Ids in `data/sources/sources.csv`, separated by `|` |
| `evidence` | Text that a retrieved passage must contain to support the answer; alternatives are separated by `|` |
| `expected_answer` | What a correct answer says. Read on aubh.edu.bh on 20 December 2026 |

Run it with `python -m scripts.poc` (see `backend/README.md`).

# Data

Everything the Knowledge Base is loaded from. `backend/scripts/ingest.py` loads it; see `backend/README.md` for how to run it.

| Path | Contents |
|---|---|
| `facts/terms.csv` | Terms with their first day of classes (`starts_on`) and last day of final exams (`ends_on`) |
| `facts/offices.csv` | Offices that facts, documents and referrals point to, matched by `name_en` |
| `facts/facts.csv` | Verified facts, one row per fact and term. `office` is an office's `name_en`. `checked_by` is the team member who checked the Arabic; a fact is published only when it is filled in |
| `facts/question_forms.csv` | Ways students ask for each `fact_key`, in English, Arabic, Gulf dialect and mixed. Used for that fact in every term |
| `sources/sources.csv` | Pages and PDFs that become documents and passages |
| `sources/pages/` | Text saved by `backend/scripts/collect.py`. Not committed: the repository is public and the text is AUBH's. Run the script to rebuild it |
| `test_questions/` | The 20 practice questions of the proof of concept |
| `glossary.csv` | AUBH terms in English and Arabic (`term_en`, `term_ar`). Used when the Arabic facts are written, by Question Understanding and by the Answer Generator |

## Facts status

The deadline facts come from the [Undergraduate Academic Calendar](https://aubh.edu.bh/undergraduate-academic-calendar/), read on 19 December 2026. The Registrar location comes from the checked mock answers.

- **All 17 facts are drafts** until a team member checks the Arabic and writes their name in `checked_by`. The Arabic sentences and question forms were drafted with `glossary.csv`.
- **Fall 2026:** the calendar page shows two Fall 2026 tables that disagree on add/drop, payment deadlines, grades release and the term break. Only the rows both tables agree on are facts. Ask the Registrar's Office before adding the others. The page itself is still loaded as a passage, so a RAG answer could quote either table until the page is fixed.
- **Term dates:** `starts_on` is the first day of classes and `ends_on` the last day of final exams. Between terms, only the next term is eligible (Section 6, step 2).

## Glossary status

First version, 19 December 2026. Every Arabic term must be checked by a team member before the Arabic facts are written from it.

- Taken from the team-written Arabic in `web/mocks/answers.ts`: add/drop, withdraw from a course, W, course, credit hours, cumulative GPA, transcript, tuition and fees, Student Portal, student ID, major, Spring, Undergraduate Academic Calendar, Student Handbook, Registrar’s Office, Admissions Office, Finance Department, Fawateer, BenefitPay, bank transfer, proof of payment, payment link, Student Commons, and the four majors.
- Drafted, not yet checked: Fall, Summer, term, final exams, academic advisor, student visa, residency permit, helpdesk request.
- Student Commons stays in English, as the building's name on campus.
- Students often say مادة for a course; the formal term used in answers is مقرر.

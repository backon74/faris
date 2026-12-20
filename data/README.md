# Data

Everything the Knowledge Base is loaded from. `backend/scripts/ingest.py` loads it; see `backend/README.md` for how to run it.

| Path | Contents |
|---|---|
| `facts/terms.csv` | Terms with their first day of classes (`starts_on`) and last day of final exams (`ends_on`) |
| `facts/offices.csv` | Offices that facts, documents and referrals point to, matched by `name_en` |
| `facts/facts.csv` | Verified facts, one row per fact and term. `office` is an office's `name_en`. `checked_by` is the team member who checked the Arabic; a fact is published only when it is filled in |
| `facts/question_forms.csv` | Ways students ask for each `fact_key`, in English, Arabic, Gulf dialect and mixed. Used for that fact in every term |
| `sources/sources.csv` | The 67 pages and PDFs that become documents and passages |
| `sources/cuts.csv` | Text of a source that is left out, with the reason: template text, text that is wrong or old, and repeats. A cut that no longer matches stops `collect.py`, so it is not forgotten when AUBH changes a page |
| `catalog/` | The course tables of the 13 undergraduate catalogs (below) |
| `settings.csv` | Tuned values of the `settings` table, written by `ingest.py --tuned-settings` |
| `sources/pages/` | Text saved by `backend/scripts/collect.py`. Not committed: the repository is public and the text is AUBH's. Run the script to rebuild it |
| `test_questions/` | The 20 practice questions of the proof of concept, 131 questions written from the documents and 40 new ones |
| `glossary.csv` | AUBH terms in English and Arabic (`term_en`, `term_ar`). Used when the Arabic facts are written, by Question Understanding and by the Answer Generator |

## Catalogs

| File | Contents |
|---|---|
| `catalog/programs.csv` | The programs, with the address, year and checksum of each catalog |
| `catalog/curriculum.csv` | Every course of every program: group, credits, prerequisites and the page it is on |
| `catalog/study_plans.csv` | The study plans by year and semester |
| `catalog/corrections.csv` | Mistakes in the catalogs. Their text is left out, and Faris says that the catalog looks wrong there |

`backend/scripts/catalog.py` reads the tables from the PDFs and prints `CHECK` when credits do not add up. Run it only when AUBH publishes new catalogs: `collect.py` compares the checksums and says so. The Accounting & Technology catalog (2025-2026) was typed by hand, because its layout is different.

**To ask AUBH.** These are mistakes or differences in AUBH's own documents:

- Multimedia Design catalog, page 74: the prerequisites next to the general education courses belong to other courses.
- Multimedia Design catalog, page 76: the study plan adds up to 119 of 125 credits. MATH 115 has no credits and COSC 101 is missing.
- Civil Engineering (diploma holders): the study plan adds up to 72 credits and the program says 75.
- Computer Science (diploma holders): the first semester says 14 credits and its courses add up to 16.
- Student housing: one page gives BHD 320 and BD 3200 a month for the same rooms. The price is left out.
- Most credits in a semester: 18 in one document and 19 in another.

## Facts status

The deadline facts come from the [Undergraduate Academic Calendar](https://aubh.edu.bh/undergraduate-academic-calendar/), read on 19 December 2026. The Registrar location comes from the checked mock answers.

- **All 17 facts are drafts** until a team member checks the Arabic and writes their name in `checked_by`. The Arabic sentences and question forms were drafted with `glossary.csv`.
- **Fall 2026:** the calendar page shows two Fall 2026 tables that disagree on add/drop, payment deadlines, grades release and the term break. Only the rows both tables agree on are facts. Ask the Registrar's Office before adding the others. The page itself is still loaded as a passage, so a RAG answer could quote either table until the page is fixed.
- **Term dates:** `starts_on` is the first day of classes and `ends_on` the last day of final exams. Between terms, only the next term is eligible (Section 6, step 2).

## Glossary status

First version 19 December 2026, 24 course and program terms added on 20 December. Every Arabic term must be checked by a team member before the Arabic facts are written from it.

- Taken from the team-written Arabic in `web/mocks/answers.ts`: add/drop, withdraw from a course, W, course, credit hours, cumulative GPA, transcript, tuition and fees, Student Portal, student ID, major, Spring, Undergraduate Academic Calendar, Student Handbook, Registrar’s Office, Admissions Office, Finance Department, Fawateer, BenefitPay, bank transfer, proof of payment, payment link, Student Commons, and the four majors.
- Drafted, not yet checked: Fall, Summer, term, final exams, academic advisor, student visa, residency permit, helpdesk request.
- Student Commons stays in English, as the building's name on campus.
- Students often say مادة for a course; the formal term used in answers is مقرر.

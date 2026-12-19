# Data

List of AUBH sources, the scripts that collect, split and embed them, and the script that loads the knowledge base. The knowledge base can be rebuilt from the saved source pages by rerunning the loading script.

| Path | Contents |
|---|---|
| `glossary.csv` | AUBH terms in English and Arabic (`term_en`, `term_ar`). Used when the Arabic facts are written, by Question Understanding (to turn dialect and mixed questions into standard English terms) and by the Answer Generator (design contract, Sections 4 and 6) |

## Glossary status

First version, 19 December 2026. Every Arabic term must be checked by a team member before the Arabic facts are written from it.

- Taken from the team-written Arabic in `web/mocks/answers.ts`: add/drop, withdraw from a course, W, course, credit hours, cumulative GPA, transcript, tuition and fees, Student Portal, student ID, major, Spring, Undergraduate Academic Calendar, Student Handbook, Registrar’s Office, Admissions Office, Finance Department, Fawateer, BenefitPay, bank transfer, proof of payment, payment link, Student Commons, and the four majors.
- Drafted, not yet checked: Fall, Summer, term, final exams, academic advisor, student visa, residency permit, helpdesk request.
- Student Commons stays in English, as the building's name on campus.
- Students often say مادة for a course; the formal term used in answers is مقرر.

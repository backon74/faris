"""Writes the passages about programs and courses from data/catalog.

The tables were read from AUBH's catalogs by scripts/catalog.py. Here each
part of a program becomes one passage that makes sense on its own: it names
the program, the kind of course and the credits, so "electives in Finance"
finds the list and not only a sentence about electives. A course gets one
passage with its credits, what is needed before it, what it opens, and the
programs that use it.
"""

import collections
import csv
import io
import re
from functools import lru_cache

from pypdf import PdfReader

from scripts import collect

PLACE = {"1": "first", "2": "second", "3": "third", "4": "fourth"}
ELECTIVE_GROUPS = ("Major electives", "Professional electives")
CORE_GROUPS = ("Program core requirements", "Computing requirements", "Major requirements")
GENERAL_LISTS = (
    "Mathematics list",
    "Arts and humanities list",
    "Natural sciences list",
    "Social and behavioral sciences list",
)
CODE = re.compile(r"[A-Z]{4} \d{3}[A-Z]?")


def _read(name: str) -> list[dict[str, str]]:
    path = collect.REPO / "data" / "catalog" / name
    with path.open(encoding="utf-8") as file:
        return [{key: (value or "").strip() for key, value in row.items()} for row in csv.DictReader(file)]


@lru_cache
def programs() -> list[dict[str, str]]:
    return _read("programs.csv")


@lru_cache
def curriculum() -> list[dict[str, str]]:
    """The course rows, with the corrections applied: a value that is clearly
    wrong in the catalog is left out, and the passage says so."""
    wrong = {
        (row["major"], row["group"], row["code"])
        for row in _read("corrections.csv")
        if row["field"] == "prerequisites"
    }
    rows = []
    for row in _read("curriculum.csv"):
        if any(
            key in wrong
            for key in ((row["major"], row["group"], row["code"]), (row["major"], row["group"], "*"))
        ):
            row = {**row, "prerequisites": "", "wrong": "yes"}
        rows.append(row)
    return rows


FEE_ROW = re.compile(
    r"^\|([^|]+)\|\s*(Bachelor of [^|]+?)\s*\|([^|]*BHD[^|]*)\|\s*(BHD [\d,]+)\s*\|", re.MULTILINE
)


def fee_passages(body: str) -> list[tuple[str, str, str]]:
    """The fee table has a row for each program, and a search for one program
    does not find a long table well. So each row is also a passage of its own:
    (major, heading, text)."""

    def same(name: str) -> str:
        return name.replace("&", "and").lower()

    by_name = {same(program["name"]): program for program in programs()}
    found = []
    for college, name, fees, total in FEE_ROW.findall(body):
        program = by_name.get(same(name))
        if program is None:
            continue
        lines = re.findall(r"\*\*([^*:]+):\*\*\s*(BHD [\d,]+)", fees)
        resources = re.search(rf"\| Learning Resources Fee - {college.strip()[:14]}[^|]*\|\s*([\d,]+)", body)
        found.append(
            (
                program["major"],
                f"Tuition fees and cost of the {program['short_name']}",
                f"The fees of the {program['name']} ({program['short_name']}), {college.strip()}:\n"
                + "".join(f"- {label}: {amount}\n" for label, amount in lines)
                + f"- Total program fees: {total}\n"
                + (f"- Learning Resources Fee of the college: BHD {resources[1]}\n" if resources else "")
                + "\nThe amounts are for 15 credit hours in a semester, at BHD 220 per credit hour. They can "
                "differ when a student repeats courses or takes more or fewer credits.",
            )
        )
    return found


@lru_cache
def titles() -> dict[str, str]:
    names: dict[str, str] = {}
    for row in curriculum():
        codes = row["code"].split("/")
        parts = row["title"].split("/") if len(codes) == 2 else [row["title"]]
        for index, code in enumerate(codes):
            if CODE.fullmatch(code):
                names.setdefault(code, parts[index].strip() if len(parts) == len(codes) else row["title"])
    return names


def notes(major: str, part: str) -> list[str]:
    return [
        row["note"]
        for row in _read("corrections.csv")
        if row["major"] == major and row["part"] == part and row["note"]
    ]


def plural(number: str) -> str:
    return f"{number} credit" + ("" if number == "1" else "s")


def needs_text(prerequisites: str) -> str:
    """The catalog's short forms, written out."""
    text = prerequisites.replace("If CBM Student", "Business and Management students")
    text = text.replace("If CEC Student", "Engineering and Computing students")
    return re.sub(r"(^|, )co-requisite ", lambda m: f"{m[1]}in the same semester as ", text)


def course_line(row: dict[str, str]) -> str:
    needs = row["prerequisites"]
    names = f"- {row['code']} {row['title']} ({plural(row['credits'])})"
    if row.get("wrong"):
        return names
    if needs.startswith("co-requisite"):
        return f"{names}. Taken {needs_text(needs)}"
    return f"{names}. Prerequisites: {needs_text(needs)}" if needs else f"{names}. No prerequisite listed"


def group_rows(major: str, track: str) -> "collections.OrderedDict[str, dict]":
    groups: collections.OrderedDict[str, dict] = collections.OrderedDict()
    for row in curriculum():
        if (row["major"], row["track"]) != (major, track):
            continue
        group = groups.setdefault(row["group"], {"credits": "", "notes": [], "courses": []})
        if row["group_credits"]:
            group["credits"] = row["group_credits"]
        elif row["note"]:
            note = re.sub(
                r"\s*(of the general Education )?(tabulated|listed) below|\(Free General Education Electives\)",
                "",
                row["note"],
            )
            group["notes"].append(re.sub(r"\s+([.,])", r"\1", note).replace("**", "").lstrip("*").strip())
        elif row["code"]:
            group["courses"].append(row)
    return groups


def program_markdown(program: dict[str, str]) -> str:
    """One catalog. Students who enter with a diploma have their own tables."""
    tracks = dict.fromkeys(row["track"] for row in curriculum() if row["major"] == program["major"])
    return "\n\n".join(text for track in tracks for text in _track(program, track))


def _track(program: dict[str, str], track: str) -> list[str]:
    major, short, year = program["major"], program["short_name"], program["catalog_year"]
    diploma = track == "diploma"
    who = " for students who enter with a diploma" if diploma else ""
    title = f"{short}{who}"
    groups = group_rows(major, track)
    total = groups["Program total"]["credits"]
    intro = f"From the {year} catalog of the {program['name']}{who}."
    out: list[str] = []

    # Overview
    lines = [
        f"{intro} {program['college']}.",
        f"The {title} needs {total} credits in total, with a cumulative GPA of 2.0 or better.",
        "The course requirements by group:",
    ]
    shown = [
        name for name in ("Remedial courses", "General education requirements", *CORE_GROUPS, *ELECTIVE_GROUPS, "Internship")
        if name in groups and groups[name]["credits"]
    ]  # fmt: skip
    counted = sum(
        int(groups[name]["credits"]) for name in shown if name not in ("Internship", "Remedial courses")
    )
    for name in shown:
        extra = ""
        if name == "Internship" and counted == int(total):
            extra = " (already counted in the major requirements)"
        if name == "Remedial courses" and counted + int(
            groups.get("Internship", {}).get("credits") or 0
        ) >= int(total):
            extra = " (on top of the total)"
        lines.append(f"- {name}: {plural(groups[name]['credits'])}{extra}")
    lines.append(
        f"These are the requirements of the {year} catalog. A student follows the catalog of the year they entered AUBH."
    )
    out.append(
        f"# {title}: course requirements and credits\n\n" + "\n".join(lines + notes(major, "overview"))
    )

    # General education: the required courses, then the lists to choose from
    general = [
        name
        for name in groups
        if name
        not in (
            *CORE_GROUPS,
            *ELECTIVE_GROUPS,
            *GENERAL_LISTS,
            "Internship",
            "Program total",
            "Remedial courses",
        )
    ]
    lines = [
        f"{intro} General education requirements: {plural(groups['General education requirements']['credits'])}."
    ]
    for name in general[1:]:
        lines.append(f"{name} ({plural(groups[name]['credits'])}):")
        lines += [course_line(row) for row in groups[name]["courses"]]
        lines += [f"- {note}" for note in groups[name]["notes"]]
    lines += notes(major, "general")
    out.append(f"# {title}: general education requirements\n\n" + "\n".join(lines))
    for part, names in (
        ("mathematics, arts and humanities", GENERAL_LISTS[:2]),
        ("natural sciences", GENERAL_LISTS[2:3]),
        ("social and behavioral sciences", GENERAL_LISTS[3:]),
    ):
        lists = [name for name in names if groups.get(name, {}).get("courses")]
        if lists:
            lines = [f"{intro} General education courses a student can choose from:"]
            for name in lists:
                lines.append(f"{name}:")
                lines += [course_line(row) for row in groups[name]["courses"]]
            lines += notes(major, "general")
            out.append(f"# {title}: general education electives, {part}\n\n" + "\n".join(lines))

    # Core, major, electives
    if "Remedial courses" in groups:
        rows = groups["Remedial courses"]["courses"]
        out.append(f"# {title}: remedial courses\n\n" + "\n".join([intro, *map(course_line, rows)]))
    for name in CORE_GROUPS:
        if name in groups:
            lines = [
                f"{intro} {name}: {plural(groups[name]['credits'])}. Every student in the program takes these courses."
            ]
            lines += [course_line(row) for row in groups[name]["courses"]] + groups[name]["notes"]
            out.append(f"# {title}: {name.lower()}\n\n" + "\n".join(lines))
    lines = [f"{intro} Electives a student can take:"]
    for name in ELECTIVE_GROUPS:
        if name in groups:
            lines.append(f"{name}: {plural(groups[name]['credits'])}.")
            lines += groups[name]["notes"] + [course_line(row) for row in groups[name]["courses"]]
    out.append(f"# {title}: electives (major electives and professional electives)\n\n" + "\n".join(lines))
    if groups.get("Internship", {}).get("notes"):
        out.append(f"# {title}: internship\n\n" + "\n".join([intro, *groups["Internship"]["notes"]]))

    # Study plan
    plan = [row for row in _read("study_plans.csv") if (row["major"], row["track"]) == (major, track)]
    for number in dict.fromkeys(row["year"] for row in plan):
        rows = [row for row in plan if row["year"] == number]
        lines = [f"{intro} The proposed study plan for the {PLACE[number]} year:"]
        for semester in dict.fromkeys(row["semester"] for row in rows):
            courses = [row for row in rows if row["semester"] == semester]
            name = "Summer" if semester == "Summer" else f"Semester {semester}"
            credits = sum(int(row["credits"] or 0) for row in courses)
            lines.append(f"{name} ({plural(str(credits))}):")
            for row in courses:
                code = "" if not row["code"] or row["code"].startswith("XXXX") else row["code"] + " "
                count = f" ({plural(row['credits'])})" if row["credits"] else ""
                # Prerequisites are sometimes printed over the title, so a known course keeps its own title.
                name = titles().get(row["code"]) or re.sub(r"\s+[lI]+$", "", row["title"].replace("*", ""))
                lines.append(f"- {code}{name}{count}")
        out.append(
            f"# {title}: study plan, {PLACE[number]} year\n\n"
            + "\n".join(lines + notes(major, f"plan-{number}"))
        )
    return out


# -------------------------------------------------------------- Courses

START = re.compile(r"\n(?=[A-Z]{4} ?\d{3}[A-Z]? ?(?:/|[A-Z\"'“(]|\d-?D|\n|$))")
FIRST = re.compile(r"([A-Z]{4}) ?(\d{3}[A-Z]?)(?:\s*/\s*([A-Z]{4}) ?(\d{3}[A-Z]?))?\s*")


def descriptions(data: bytes) -> dict[str, tuple[str, str]]:
    """{code: (other code of the same course, description)}"""
    pages = [page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages]
    first = next(
        i
        for i, text in enumerate(pages)
        if re.search(r"Course Descriptions\s*\d*\s*$", text) and len(text) < 60
    )
    last = next(
        i for i, text in enumerate(pages) if i > first and re.fullmatch(r"\s*\d*\s*Appendix\s*\d*\s*", text)
    )
    text = "\n".join(
        re.sub(r"^\s*\d*\s*\n?Course Descriptions\s*\n", "", page) for page in pages[first + 1 : last]
    )
    found: dict[str, tuple[str, str]] = {}
    for part in START.split("\n" + text):
        match = FIRST.match(part.strip())
        if not match:
            continue
        one = f"{match[1]} {match[2]}"
        two = f"{match[3]} {match[4]}" if match[3] else ""
        body = re.sub(r"\s+", " ", re.sub(r"-\s*\n", "-", part.strip()[match.end() :])).strip()
        body = re.sub(r"\((?:Pre|Co)-?\s?requisites?[^)]*\)?\.?", "", body, flags=re.IGNORECASE).strip()
        found[one] = (two, body)
        if two:
            found[two] = (one, body)
    return found


def courses_markdown(data: bytes) -> str:
    about = descriptions(data)
    short = {program["major"]: program["short_name"] for program in programs()}
    rows: dict[str, list[dict[str, str]]] = {}
    for row in curriculum():
        for code in row["code"].split("/"):
            if CODE.fullmatch(code):
                rows.setdefault(code, []).append(row)
    needed_by: dict[str, set[str]] = {}
    for code, mine in rows.items():
        for row in mine:
            for before in CODE.findall(row["prerequisites"].split("co-requisite")[0]):
                if before != code:
                    needed_by.setdefault(before, set()).add(code)
    plans: dict[str, list[str]] = {}
    for row in _read("study_plans.csv"):
        if row["track"] == "standard":
            when = f"{PLACE[row['year']]} year, " + (
                "summer" if row["semester"] == "Summer" else f"semester {row['semester']}"
            )
            for code in row["code"].split("/"):
                plans.setdefault(code, []).append(f"{short[row['major']]} ({when})")

    out = [_program_list()]
    for code in sorted(
        set(rows) | {code for code in about if int(code[5:8]) < 500 and not code.startswith("COPS")}
    ):
        other, text = about.get(code, ("", ""))
        mine = rows.get(code, [])
        name = (
            titles().get(code) or text.split(" This course")[0].strip(' "')
            if len(text.split(" This course")[0]) < 90
            else ""
        )
        name = titles().get(code) or name
        text = re.sub(rf"^/?{re.escape(name)}[\s:]*", "", text, flags=re.IGNORECASE) if name else text
        if not mine and not text:
            continue
        head = f"{code} {name}".strip() if name else code
        lines = [f"{head} is a {mine[0]['credits']}-credit course." if mine else head]
        if other:
            lines.append(
                f"{code} and {other} are the same course: some programs use one code and some the other."
            )
        lines += _prerequisites(code, mine, short)
        opens = sorted(needed_by.get(code, ()))
        if opens:
            lines.append(
                f"Courses that list {code} as a prerequisite: "
                + ", ".join(f"{c} {titles()[c]}" for c in opens)
                + "."
            )
        for label, groups in (
            ("Required in", ("Remedial courses", *CORE_GROUPS)),
            ("Major elective in", ("Major electives",)),
        ):
            majors = dict.fromkeys(
                short[r["major"]] for r in mine if r["group"] in groups and r["track"] == "standard"
            )
            if majors:
                lines.append(f"{label}: {', '.join(majors)}.")
        general = [r for r in mine if r["group"] not in ("Remedial courses", *CORE_GROUPS, "Major electives")]
        chosen = [r for r in general if r["group"] in GENERAL_LISTS]
        required = [r for r in general if r["group"] not in GENERAL_LISTS]
        if required:
            lines.append(f"In the general education requirements of {_count(required, short)}.")
        if chosen:
            lines.append(f"A general education elective in {_count(chosen, short)}.")
        if plans.get(code):
            lines.append("In the proposed study plan: " + "; ".join(plans[code]) + ".")
        if not mine:
            lines.append(
                "It is in the course descriptions, but not in the course list of an undergraduate program."
            )
        if text:
            lines.append(f"What it covers: {text}")
        out.append(f"# {head}\n\n" + "\n".join(lines))
    return "\n\n".join(out)


def _count(rows: list[dict[str, str]], short: dict[str, str]) -> str:
    majors = list(dict.fromkeys(row["major"] for row in rows))
    if len(majors) == len(short):
        return "all undergraduate programs"
    if len(majors) > 6:
        return f"{len(majors)} of the {len(short)} undergraduate programs"
    return ", ".join(short[major] for major in majors)


def _prerequisites(code: str, rows: list[dict[str, str]], short: dict[str, str]) -> list[str]:
    """The same for every program, or one line for each different answer."""
    by_text: dict[str, list[str]] = {}
    for row in rows:
        if not row.get("wrong") and row["track"] == "standard":
            by_text.setdefault(row["prerequisites"], []).append(short[row["major"]])
    if not by_text:
        by_text = {row["prerequisites"]: [short[row["major"]]] for row in rows if not row.get("wrong")}
    if not by_text:
        return []

    def named(text: str) -> str:
        return CODE.sub(
            lambda m: f"{m[0]} {titles()[m[0]]}" if m[0] in titles() and m[0] != code else m[0],
            needs_text(text),
        )

    texts = {named(text) or "none listed": list(dict.fromkeys(majors)) for text, majors in by_text.items()}
    if len(texts) == 1:
        return [f"Prerequisites (what a student needs before {code}): {next(iter(texts))}."]
    return [f"Prerequisites (what a student needs before {code}) depend on the program:"] + [
        f"- {', '.join(majors)}: {text}" for text, majors in texts.items()
    ]


def _program_list() -> str:
    lines = ["AUBH offers these undergraduate programs (majors), with the credits each one needs:"]
    for college in dict.fromkeys(program["college"] for program in programs()):
        lines.append(f"{college}:")
        for program in programs():
            if program["college"] == college:
                total = group_rows(program["major"], "standard")["Program total"]["credits"]
                lines.append(f"- {program['name']} ({total} credits)")
    return "# Undergraduate programs (majors) at AUBH\n\n" + "\n".join(lines)

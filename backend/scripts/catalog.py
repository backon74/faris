"""Reads the course tables of AUBH's program catalogs into data/catalog.

    pip install pdfplumber
    python -m scripts.catalog

Run it when AUBH publishes a new catalog, look at the changes with git diff,
and commit them. The tables are facts that a person can check (codes,
credits, prerequisites), so they are kept as CSV files. Plain text from these
PDFs mixes the columns up, which is why each word is placed by its position
on the page.

The catalog checks the reading: the courses of a required group must add up
to the credits printed next to its name, and the groups to the credits of the
program. Every difference is printed. A value that the catalog itself has
wrong is listed in data/catalog/corrections.csv, never changed silently.
"""

import collections
import csv
import hashlib
import io
import itertools
import logging
import re
import sys
from pathlib import Path

import httpx

from scripts.collect import USER_AGENT

CATALOG = Path(__file__).resolve().parents[2] / "data" / "catalog"
CURRICULUM = (
    "major",
    "track",
    "group",
    "group_credits",
    "code",
    "title",
    "credits",
    "prerequisites",
    "note",
    "page",
)
PLANS = ("major", "track", "year", "semester", "code", "title", "credits", "page")

# The catalog prints some group names with spaces inside words ("P rogram Elec tives").
GROUPS = {
    re.sub(r"\W", "", name).lower(): shown
    for name, shown in {
        "General Education Requirements": "General education requirements",
        "National Requirements": "National requirements",
        "English Requirements": "English requirements",
        "Mathematics Requirements": "Mathematics requirements",
        "ICT Requirements": "ICT requirements",
        "Lifelong Learning Requirements": "Lifelong learning requirements",
        "Social and Behavioral Science Requirements": "Social and behavioral science requirements",
        "Natural Science Requirements": "Natural science requirements",
        "Arts and Humanities Requirements": "Arts and humanities requirements",
        "Free General Education Electives": "Free general education electives",
        "Program Core Requirments": "Program core requirements",
        "Program Core Requirements": "Program core requirements",
        "Computing Requirements": "Computing requirements",
        "Program Major Requirements": "Major requirements",
        "Program Major Electives Options": "Major electives",
        "Program Major Elective Options": "Major electives",
        "Program Major Electives": "Major electives",
        "Professional Elective Options": "Professional electives",
        "Professional Electives Options": "Professional electives",
        "Professional Electives": "Professional electives",
        "Internship": "Internship",
        "Remedial Courses": "Remedial courses",
        "Program Total Credits": "Program total",
        "Mathematics List": "Mathematics list",
        "Arts and Humanities List": "Arts and humanities list",
        "Natural Sciences List": "Natural sciences list",
        "Social and Behavioral Sciences List": "Social and behavioral sciences list",
    }.items()
}
# These groups say how many credits to choose, so their courses do not add up to the total.
CHOICE = {
    "General education requirements", "Natural science requirements", "Arts and humanities requirements",
    "Free general education electives", "Major electives", "Professional electives", "Internship", "Program total",
    "Social and behavioral science requirements",
}  # fmt: skip
NOT_TEXT = re.compile(
    r"^(Course Code|C[A-Z]{2} Undergraduate Programs|CEC Bridging|Curriculum Plan|College of|\d+$)"
)
TERMS = {"1": "First", "2": "Second", "3": "Third", "4": "Fourth"}


def words_of(page) -> list[dict]:
    """Words from single characters: a space or a wide gap ends a word."""
    words: list[dict] = []
    last = None
    for char in sorted(page.chars, key=lambda c: (round(c["top"], 1), c["x0"])):
        if not char["text"].strip():
            last = None
            continue
        gap = None if last is None else char["x0"] - last["x1"]
        if gap is not None and abs(char["top"] - last["top"]) < 1 and -1.5 < gap < char["size"] * 0.2:
            words[-1]["text"] += char["text"]
            words[-1]["x1"] = char["x1"]
        else:
            words.append({key: char[key] for key in ("text", "x0", "x1", "top", "bottom")})
        last = char
    return words


def middle(word: dict) -> float:
    return (word["top"] + word["bottom"]) / 2


def join(words: list[dict]) -> str:
    text = " ".join(w["text"] for w in sorted(words, key=lambda w: (round(middle(w) / 3), w["x0"])))
    return re.sub(r"\s+([,:;.)])", r"\1", text).strip()


def lines_of(words: list[dict], tolerance: float = 2.2) -> list[tuple[float, list[dict]]]:
    lines: list[tuple[float, list[dict]]] = []
    for word in sorted(words, key=lambda w: (middle(w), w["x0"])):
        if lines and abs(lines[-1][0] - middle(word)) <= tolerance:
            lines[-1][1].append(word)
        else:
            lines.append((middle(word), [word]))
    return [(y, sorted(line, key=lambda w: w["x0"])) for y, line in lines]


def group_name(text: str) -> str | None:
    return GROUPS.get(re.sub(r"\W", "", text).lower())


def is_code(line: list[dict]) -> bool:
    return (
        len(line) >= 2
        and re.match(r"^[A-Z]{4}$", line[0]["text"]) is not None
        and re.match(r"^\d{3}", line[1]["text"]) is not None
    )


def read_table(page) -> list[dict]:
    """The rows of a "Curriculum Plan" page, from top to bottom."""
    words = words_of(page)
    lines = lines_of(words)
    # Codes also stand in the prerequisites, on the right half of the page.
    coded = [(y, line) for y, line in lines if is_code(line) and line[0]["x0"] < page.width * 0.3]
    digits = collections.Counter(
        round(w["x0"] / 4) for w in words if re.fullmatch(r"\d", w["text"]) and w["x0"] > page.width * 0.4
    )
    credits_x = digits.most_common(1)[0][0] * 4
    starts: collections.Counter = collections.Counter()
    for _, line in coded:
        gap = next((b for a, b in itertools.pairwise(line) if b["x0"] - a["x1"] > 14), None)
        if gap and gap["x0"] < credits_x - 30:
            starts[round(gap["x0"])] += 1
    title_x = min(x for x, count in starts.items() if count >= 2)

    rows: list[dict] = []
    for y, line in coded:
        code = join([w for w in line if w["x0"] < title_x - 3])
        rows.append({"y": y, "kind": "course", "code": code, "title": [], "credits": [], "pre": []})
    for y, line in lines:
        text = join(line)
        if re.search(r"totalcredits", text.replace(" ", ""), re.IGNORECASE):
            name = group_name(re.split("totalcredits", text.replace(" ", ""), flags=re.IGNORECASE)[0])
            name = name or group_name(re.sub(r"[\d ]+$", "", text))
            if name is None:
                raise ValueError(f"unknown group {text!r}")
            numbers = re.sub(r"\D", "", join([w for w in line if w["x0"] > credits_x - 14]))
            rows.append({"y": y, "kind": "group", "name": name, "credits": numbers})
    courses = [row for row in rows if row["kind"] == "course"]
    taken = {row["y"] for row in rows if row["kind"] == "group"}
    for y, line in lines:
        if y in taken:
            continue
        coded_line = any(row["y"] == y for row in courses)
        text = join(line)
        if not coded_line and line[0]["x0"] < title_x - 25:
            if group_name(text):
                rows.append({"y": y, "kind": "group", "name": group_name(text), "credits": ""})
            elif not NOT_TEXT.match(text):
                rows.append({"y": y, "kind": "note", "text": text})
            continue
        for word in line:
            if coded_line and word["x0"] < title_x - 3:
                continue
            row = min(courses, key=lambda r: abs(r["y"] - y))
            if abs(row["y"] - y) > 14:
                continue
            if word["x0"] < credits_x - 12:
                row["title"].append(word)
            elif abs(word["x0"] - credits_x) < 9 and re.fullmatch(r"\d{1,2}", word["text"]):
                row["credits"].append(word)
            else:
                row["pre"].append(word)
    for row in courses:
        row["title"], row["credits"], row["pre"] = join(row["title"]), join(row["credits"]), join(row["pre"])
    return sorted(rows, key=lambda row: row["y"])


CODE_PART = re.compile(r"^([A-Z]{4}|X{3,4}|\d{3}[A-Z]?|[A-Z]{4}/.*|\d{3}[A-Z]?/[A-Z]{4}|/)$")


def read_plan(page) -> list[dict]:
    """The "Proposed Study Plan" page: two semesters side by side, and a
    summer on its own."""
    words = words_of(page)
    lines = lines_of(words, 3)
    headers = [
        (y, line)
        for y, line in lines
        if any(w["text"] == "CH" for w in line) and any(w["text"] == "Code" for w in line)
    ]
    found: list[dict] = []
    for index, (top, header) in enumerate(headers):
        bottom = headers[index + 1][0] - 14 if index + 1 < len(headers) else page.height
        credit_heads = [w for w in header if w["text"] == "CH"]
        codes = [w for w in header if w["text"] == "Code"]
        starts = [code["x0"] - 34 for code in codes]
        names = [w for y, line in lines_of(words, 4) if top - 24 < y < top - 4 for w in line]
        if not any("emester" in w["text"] for w in names):
            continue  # a table without a semester above it
        for side, credit in enumerate(credit_heads):
            left = starts[side] if side else 0
            end = starts[side + 1] if side + 1 < len(starts) else page.width
            block = [w for w in words if top + 4 < middle(w) < bottom and left < w["x0"] < end]
            label = join([w for w in names if left - 25 < w["x0"] < end - 25])
            totals = [w for w in block if w["text"].upper() == "TOTAL"]
            total_y = middle(totals[0]) if totals else bottom
            # The credits are centered under their total, not always under the word CH.
            sums = [
                w
                for w in block
                if totals and abs(middle(w) - total_y) < 5 and re.fullmatch(r"\d{1,2}", w["text"])
            ]
            center = (sums[0]["x0"] + sums[0]["x1"]) / 2 if sums else (credit["x0"] + credit["x1"]) / 2
            near = [w for w in block if abs((w["x0"] + w["x1"]) / 2 - center) < 7]
            # A long prerequisite can be printed over the credits ("3t:").
            anchors = [
                w for w in near if re.fullmatch(r"\d{1,2}|\d[a-z]:", w["text"]) and middle(w) < total_y - 4
            ]
            printed = sums[0]["text"] if sums else ""
            rows = [
                {"credits": re.sub(r"\D", "", a["text"]), "y": middle(a), "code": [], "title": []}
                for a in anchors
            ]
            for word in block:
                if word in anchors or middle(word) >= total_y - 4 or not rows or word["x0"] >= center - 8:
                    continue
                row = min(rows, key=lambda r: abs(r["y"] - middle(word)))
                is_code_word = CODE_PART.match(word["text"]) and word["x0"] < codes[side]["x1"] + 25
                row["code" if is_code_word else "title"].append(word)
            number = re.search(r"(\d)", label)
            if number and any(row["semester"] == number.group(1) for row in found):
                number = None  # the summer between two years, whose name is a picture or has no number
            for row in rows:
                found.append(
                    {
                        "semester": number.group(1) if number else "Summer",
                        "code": re.sub(r"\s*/\s*", "/", join(row["code"])),
                        "title": join(row["title"]),
                        "credits": row["credits"],
                        "printed_total": printed,
                    }
                )
    return found


def check_plan(major: str, rows: list[dict], program_credits: dict[str, int]) -> list[str]:
    problems = []
    for track in dict.fromkeys(row["track"] for row in rows):
        mine = [row for row in rows if row["track"] == track]
        for semester in dict.fromkeys(row["semester"] for row in mine):
            group = [row for row in mine if row["semester"] == semester]
            total = sum(int(row["credits"]) for row in group)
            if str(total) != group[0]["printed_total"]:
                problems.append(
                    f"{major} {track} plan: semester {semester} says {group[0]['printed_total']}, reads {total}"
                )
        total = sum(int(row["credits"]) for row in mine)
        if total != program_credits.get(track):
            problems.append(
                f"{major} {track} plan: adds up to {total}, the program is {program_credits.get(track)}"
            )
    return problems


def tidy_prerequisites(text: str) -> str:
    text = re.sub(r"[Cc]o-? ?[Rr]equisite:?(?: of)? *", "co-requisite ", text)
    text = re.sub(r"\b([A-Z]{4}) ?(\d{3}) ?(L?)\b", r"\1 \2\3", text)
    text = re.sub(r"(\b[A-Z]{4} ?\d{3}L?)(?=[Mm]inimum|[A-Z]{4} ?\d)", r"\1, ", text)
    text = re.sub(r"(?<=\d[\dL])(?=[a-zI])", " ", text)
    text = re.sub(r"(?<=\S)\s*(?=If [A-Z][\w ]+ Student:)", "; ", text)
    text = re.sub(r"(?<=[\dL]),?\s*(?=co-requisite)", ", ", text)
    text = re.sub(r"^and |,\s*,", "", text)
    return re.sub(r"\s+", " ", text.replace(" ,", ",")).strip(" ,;")


def read_catalog(data: bytes, major: str) -> tuple[list[dict], list[dict]]:
    import pdfplumber  # only needed here, not by the app

    curriculum: list[dict] = []
    plans: list[dict] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        group, group_credits, track = "", "", "standard"
        for number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            track = "diploma" if "entering with diploma" in text else "standard"
            if "Curriculum Plan" in text:
                for row in read_table(page):
                    base = {"major": major, "track": track, "page": number}
                    if row["kind"] == "group":
                        group, group_credits = row["name"], row["credits"]
                        curriculum.append(base | {"group": group, "group_credits": group_credits})
                    elif row["kind"] == "note":
                        last = curriculum[-1]
                        if last.get("note") and last["group"] == group:
                            last["note"] += " " + row["text"]
                        else:
                            curriculum.append(base | {"group": group, "note": row["text"]})
                    else:
                        curriculum.append(
                            base
                            | {
                                "group": group,
                                "code": re.sub(r"\s*/\s*", "/", row["code"]),
                                "title": row["title"],
                                "credits": row["credits"],
                                "prerequisites": tidy_prerequisites(row["pre"]),
                            }
                        )
            elif "Proposed Study Plan" in text:
                year: int | str = ""  # a summer belongs to the year before it
                for row in read_plan(page):
                    semester = row["semester"]
                    if semester.isdigit():
                        year = (int(semester) + 1) // 2
                    plans.append({"major": major, "track": track, "page": number, "year": year, **row})
    return curriculum, plans


def check(major: str, rows: list[dict]) -> list[str]:
    problems = []
    for track in dict.fromkeys(row["track"] for row in rows):
        mine = [row for row in rows if row["track"] == track]
        groups = [row for row in mine if row.get("group_credits")]
        for group in groups:
            if group["group"] in CHOICE:
                continue
            courses = [r for r in mine if r["group"] == group["group"] and r.get("code")]
            total = sum(int(r["credits"] or 0) for r in courses)
            if total != int(group["group_credits"]):
                problems.append(
                    f"{major} {track}: {group['group']} says {group['group_credits']}, courses add up to {total}"
                )
        for row in mine:
            if row.get("code") and not (row["credits"] and row["title"]):
                problems.append(f"{major} {track}: {row['code']} has no credits or no title")
        top = {g["group"]: int(g["group_credits"]) for g in groups}
        parts = ("General education requirements", "Program core requirements", "Computing requirements", "Major requirements",
                 "Major electives", "Professional electives", "Internship", "Remedial courses")  # fmt: skip
        total = sum(top.get(part, 0) for part in parts)
        # Some programs count the internship inside the major, and remedial courses never count.
        inside = {0, top.get("Internship", 0)}
        remedial = {0, top.get("Remedial courses", 0)}
        if top.get("Program total") not in {total - i - r for i in inside for r in remedial}:
            problems.append(
                f"{major} {track}: the program says {top.get('Program total')}, its groups add up to {total}"
            )
    return problems


def write(path: Path, columns: tuple[str, ...], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, columns, restval="", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    logging.disable(logging.WARNING)
    with (CATALOG / "programs.csv").open(encoding="utf-8") as file:
        reader = csv.DictReader(file)
        columns = tuple(reader.fieldnames or ())
        programs = list(reader)
    curriculum: list[dict] = []
    plans: list[dict] = []
    with httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=120) as client:
        for program in programs:
            if program["read"] != "table":
                continue
            response = client.get(program["url"])
            response.raise_for_status()
            rows, plan = read_catalog(response.content, program["major"])
            program["sha256"] = hashlib.sha256(response.content).hexdigest()
            credits = {
                r["track"]: int(r["group_credits"])
                for r in rows
                if r["group"] == "Program total" and r.get("group_credits")
            }
            for problem in check(program["major"], rows) + check_plan(program["major"], plan, credits):
                print("CHECK  ", problem)
            print(
                f"{program['major']}: {sum(bool(r.get('code')) for r in rows)} course rows, {len(plan)} in the study plan"
            )
            curriculum += rows
            plans += plan
    # Programs whose catalog has another layout are typed in by hand, and kept.
    by_hand = {p["major"] for p in programs if p["read"] != "table"}
    for name, kept in (("curriculum.csv", curriculum), ("study_plans.csv", plans)):
        path = CATALOG / name
        if path.exists():
            with path.open(encoding="utf-8") as file:
                kept += [row for row in csv.DictReader(file) if row["major"] in by_hand]
    write(CATALOG / "programs.csv", columns, programs)
    write(CATALOG / "curriculum.csv", CURRICULUM, curriculum)
    write(CATALOG / "study_plans.csv", PLANS, plans)
    return 0


if __name__ == "__main__":
    sys.exit(main())

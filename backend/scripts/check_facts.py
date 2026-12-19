"""Check the Arabic of the facts, one by one, and publish the right ones.

    python -m scripts.check_facts "Your Name"

Shows each fact that nobody has checked yet. Answer y when the Arabic is
correct and says the same as the English. Your name is then written in the
checked_by column of data/facts/facts.csv, and the facts are loaded again,
which publishes them. Commit the changed file afterwards.
"""

import csv
import subprocess
import sys

from scripts.ingest import DATA

FACTS = DATA / "facts" / "facts.csv"


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        sys.exit('Give your name: python -m scripts.check_facts "Your Name"')
    name = sys.argv[1].strip()
    with FACTS.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        columns = list(reader.fieldnames or [])
        rows = list(reader)
    waiting = [row for row in rows if not row["checked_by"]]
    if not waiting:
        print("Every fact has been checked.")
    approved = 0
    for number, row in enumerate(waiting, start=1):
        print(f"\n{number} of {len(waiting)}  {row['fact_key']} {row['term_code']}")
        for column in ("headline_en", "headline_ar", "answer_en", "answer_ar"):
            print(f"  {row[column]}")
        reply = input("Is the Arabic correct? y = yes, n = no, q = stop: ").strip().lower()
        if reply == "q":
            break
        if reply == "y":
            row["checked_by"] = name
            approved += 1
    if approved:
        with FACTS.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, columns, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print(f"\n{approved} facts approved by {name}. Loading them:")
    return subprocess.call([sys.executable, "-m", "scripts.ingest", "--skip-documents"])


if __name__ == "__main__":
    sys.exit(main())

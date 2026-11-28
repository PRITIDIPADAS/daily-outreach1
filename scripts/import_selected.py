#!/usr/bin/env python3
"""Import selected faculty records into a private local CSV."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "contacts.csv"
MAX_RECORDS = 10000
FIELDS = [
    "record_id", "professor_name", "email", "title", "major", "university",
    "faculty_interest", "paper_title", "paper_topic", "publication_status",
    "personalization_source", "source_url", "research_checked", "selected",
    "permission_checked", "permission_source_url", "status", "last_contacted", "notes",
]


def parse_markdown(path: Path) -> dict[str, dict[str, str]]:
    records: dict[str, dict[str, str]] = {}
    current_id = ""
    current_name = ""
    values: dict[str, str] = {}

    def save_record() -> None:
        if not current_id or not values.get("Email"):
            return
        check = values.get("Publication check", "")
        publication_status = "identified" if "identified" in check.casefold() else "not individually verified"
        source_line = values.get(
            "Publication or faculty research source",
            values.get("Faculty directory source to check next", values.get("Faculty directory source", "")),
        )
        source_url = ""
        if "](" in source_line and source_line.endswith(")"):
            source_url = source_line.rsplit("](", 1)[1][:-1]
        records[current_id] = {
            "record_id": current_id,
            "professor_name": current_name,
            "email": values.get("Email", "").strip().lower(),
            "title": values.get("Listed role", ""),
            "major": values.get("Department or programme", ""),
            "university": values.get("Institution", ""),
            "faculty_interest": values.get(
                "Academic area in contact source",
                values.get("Academic area from contact source, not a paper topic", ""),
            ),
            "paper_title": values.get("Paper title", values.get("Publication title", "")),
            "paper_topic": values.get("Paper topic", ""),
            "publication_status": publication_status,
            "personalization_source": "source document only; verify current faculty page before use",
            "source_url": source_url,
            "research_checked": "no",
            "selected": "no",
            "permission_checked": "no",
            "permission_source_url": "",
            "status": "new",
            "last_contacted": "",
            "notes": "Imported from the source document. Confirm current identity, affiliation, research and contact invitation before selecting.",
        }

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("### "):
            save_record()
            heading = line[4:].strip()
            if len(heading) >= 6 and heading[:4].isdigit() and heading[4:6] == ". ":
                current_id = heading[:4]
                current_name = heading[6:].strip()
                values = {}
            else:
                current_id, current_name, values = "", "", {}
        elif current_id and line.startswith("**") and ":**" in line:
            label, value = line[2:].split(":**", 1)
            values[label.strip()] = value.strip()
    save_record()
    return records


def append_selected(source: Path, record_ids: list[str], output: Path = OUTPUT) -> tuple[int, list[str]]:
    if not record_ids:
        raise ValueError("Provide at least one --record-id.")
    if len(record_ids) > MAX_RECORDS:
        raise ValueError(f"Select no more than {MAX_RECORDS} records at a time.")
    available = parse_markdown(source)
    missing = [record_id for record_id in record_ids if record_id not in available]
    if missing:
        raise ValueError("Record IDs not found: " + ", ".join(missing))
    output.parent.mkdir(parents=True, exist_ok=True)
    existing: list[dict[str, str]] = []
    if output.exists():
        with output.open("r", newline="", encoding="utf-8-sig") as handle:
            existing = list(csv.DictReader(handle))
    seen = {row.get("email", "").strip().casefold() for row in existing}
    added, skipped = 0, []
    for record_id in record_ids:
        row = available[record_id]
        if row["email"] in seen:
            skipped.append(row["email"])
            continue
        existing.append(row)
        seen.add(row["email"])
        added += 1
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(existing)
    return added, skipped


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Import up to 10,000 records. Imported records remain unselected and unverified."
    )
    parser.add_argument("source", help="Path to source Markdown, kept locally")
    parser.add_argument("--record-id", action="append", required=True)
    parser.add_argument("--output", default=str(OUTPUT))
    args = parser.parse_args()
    try:
        added, skipped = append_selected(Path(args.source), args.record_id, Path(args.output))
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print(f"Added {added} record(s).")
    if skipped:
        print("Already present, skipped: " + ", ".join(skipped))
    print("All imported records start with selected=no, research_checked=no and permission_checked=no.")
    print("Verify current faculty details and an official invitation/enquiry source before changing these fields.")
    print("No email was sent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

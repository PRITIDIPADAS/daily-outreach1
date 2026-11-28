#!/usr/bin/env python3
"""Prepare individually reviewed academic outreach previews."""
from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = ROOT / "data" / "contacts.csv"
SUPPRESSION_FILE = ROOT / "data" / "do_not_contact.txt"
MAX_REVIEW_QUEUE = 5


def norm_email(value: str) -> str:
    return value.strip().casefold()


def valid_email(value: str) -> bool:
    value = value.strip()
    if any(char.isspace() for char in value) or value.count("@") != 1:
        return False
    local, domain = value.split("@")
    return bool(local and "." in domain and not domain.startswith(".") and not domain.endswith("."))


def valid_https_url(value: str) -> bool:
    parsed = urlparse(value.strip())
    return parsed.scheme == "https" and bool(parsed.netloc)


def read_contacts(path: Path = DEFAULT_CSV) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(
            f"{path} does not exist. Copy data/contacts.example.csv to data/contacts.csv "
            "and add contacts you have personally checked."
        )
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        required = {"record_id", "professor_name", "email", "major", "university",
                    "faculty_interest", "research_checked", "permission_checked",
                    "permission_source_url", "selected", "status"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError("Missing required CSV columns: " + ", ".join(sorted(missing)))
        return [{key: (value or "").strip() for key, value in row.items()} for row in reader]


def read_suppression(path: Path = SUPPRESSION_FILE) -> set[str]:
    if not path.exists():
        return set()
    return {
        norm_email(line) for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def eligible(row: dict[str, str], suppressed: set[str]) -> bool:
    email = norm_email(row.get("email", ""))
    return (
        valid_email(email)
        and email not in suppressed
        and row.get("status", "new").casefold() == "new"
        and row.get("selected", "no").casefold() == "yes"
        and row.get("research_checked", "no").casefold() == "yes"
        and row.get("permission_checked", "no").casefold() == "yes"
        and valid_https_url(row.get("source_url", ""))
        and valid_https_url(row.get("permission_source_url", ""))
        and bool(row.get("professor_name"))
        and bool(row.get("university"))
        and bool(row.get("faculty_interest"))
    )


def personalization(row: dict[str, str]) -> str:
    topic = row.get("paper_topic", "").strip()
    source = row.get("personalization_source", "").strip().casefold()
    if topic and source in {"verified paper", "verified publication", "faculty publication page"}:
        return f"I was especially interested in your work on {topic.rstrip('.')}."
    return "I would be glad to learn more about how your group approaches this area."


def render(row: dict[str, str], cv_link: str) -> str:
    title = row.get("title", "").strip().casefold()
    salutation = "Dr." if title.startswith("dr") else "Professor"
    template = (ROOT / "templates" / "email.txt").read_text(encoding="utf-8")
    return template.format(
        salutation=salutation,
        professor_name=row["professor_name"].strip(),
        university=row["university"].strip(),
        faculty_interest=row["faculty_interest"].strip(),
        personalized_sentence=personalization(row),
        cv_link=cv_link.strip() or "[add your CV link locally]",
    )


def deduplicate(rows: Iterable[dict[str, str]]) -> tuple[list[dict[str, str]], int]:
    seen: set[str] = set()
    kept: list[dict[str, str]] = []
    duplicates = 0
    for row in rows:
        key = norm_email(row.get("email", ""))
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        kept.append(row)
    return kept, duplicates


def load_local_env(path: Path = ROOT / ".env") -> None:
    """Load simple KEY=VALUE settings without requiring a third-party package."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        cleaned = line.strip()
        if not cleaned or cleaned.startswith("#") or "=" not in cleaned:
            continue
        key, value = cleaned.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def command_stats(args: argparse.Namespace) -> int:
    rows, duplicates = deduplicate(read_contacts(Path(args.csv)))
    suppressed = read_suppression(Path(args.suppression))
    print(f"Rows read: {len(rows) + duplicates}")
    print(f"Unique email addresses: {len(rows)}")
    print(f"Duplicate rows ignored: {duplicates}")
    print(f"Suppressed addresses: {sum(norm_email(row.get('email', '')) in suppressed for row in rows)}")
    print(f"Selected, research-checked and permission-checked previews available: {sum(eligible(row, suppressed) for row in rows)}")
    print("Email sent by this local preview tool: 0")
    return 0


def command_preview(args: argparse.Namespace) -> int:
    rows = read_contacts(Path(args.csv))
    suppressed = read_suppression(Path(args.suppression))
    target = norm_email(args.email)
    matches = [row for row in rows if norm_email(row.get("email", "")) == target]
    if not matches:
        print("No matching contact in the local CSV.", file=sys.stderr)
        return 2
    row = matches[0]
    if not eligible(row, suppressed):
        print("Not eligible. Check selection, research verification, invitation proof URL, email and suppression list.", file=sys.stderr)
        return 2
    cv_link = args.cv_link or os.environ.get("CV_LINK", "")
    print(render(row, cv_link))
    print("\n--- REVIEW REQUIRED: preview only. No email was sent. ---")
    return 0


def command_queue(args: argparse.Namespace) -> int:
    if not 1 <= args.limit <= MAX_REVIEW_QUEUE:
        print(f"The local preview queue is limited to 1 to {MAX_REVIEW_QUEUE} selected records.", file=sys.stderr)
        return 2
    rows, _ = deduplicate(read_contacts(Path(args.csv)))
    suppressed = read_suppression(Path(args.suppression))
    ready = [row for row in rows if eligible(row, suppressed)][:args.limit]
    for index, row in enumerate(ready, 1):
        print(f"\n{'=' * 14} PREVIEW {index}/{len(ready)} {'=' * 14}\n")
        print(render(row, args.cv_link or os.environ.get("CV_LINK", "")))
        print(f"Recipient for manual review: {row['email']}")
    print("\n--- Preview only. This local command did not send anything. ---")
    return 0


def main() -> int:
    load_local_env()
    parser = argparse.ArgumentParser(description="Prepare reviewed academic outreach previews.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, function in (("stats", command_stats), ("preview", command_preview), ("queue", command_queue)):
        item = sub.add_parser(name)
        item.add_argument("--csv", default=str(DEFAULT_CSV))
        item.add_argument("--suppression", default=str(SUPPRESSION_FILE))
        if name == "preview":
            item.add_argument("--email", required=True)
            item.add_argument("--cv-link", default="")
        elif name == "queue":
            item.add_argument("--limit", type=int, default=5)
            item.add_argument("--cv-link", default="")
        item.set_defaults(func=function)
    args = parser.parse_args()
    try:
        return args.func(args)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

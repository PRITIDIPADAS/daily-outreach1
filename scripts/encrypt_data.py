#!/usr/bin/env python3
"""Encrypt private contact data for storage in a public GitHub repository."""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate-key", action="store_true")
    parser.add_argument("--contacts", default=str(ROOT / "data" / "contacts.csv"))
    parser.add_argument("--suppression", default=str(ROOT / "data" / "do_not_contact.txt"))
    parser.add_argument("--output-dir", default=str(ROOT / "private"))
    args = parser.parse_args()

    if args.generate_key:
        print(Fernet.generate_key().decode("ascii"))
        return 0

    key = os.environ.get("DATA_ENCRYPTION_KEY", "").strip()
    if not key:
        parser.error("Set DATA_ENCRYPTION_KEY before encrypting files.")
    try:
        cipher = Fernet(key.encode("ascii"))
    except (ValueError, TypeError):
        parser.error("DATA_ENCRYPTION_KEY is not a valid Fernet key.")

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    items = [
        (Path(args.contacts), output_dir / "contacts.csv.enc"),
        (Path(args.suppression), output_dir / "do_not_contact.txt.enc"),
    ]
    written = 0
    for source, destination in items:
        if not source.exists():
            if source.name == "do_not_contact.txt":
                continue
            parser.error(f"Required contact file not found: {source}")
        encrypted = cipher.encrypt(source.read_bytes()).decode("ascii")
        destination.write_text(encrypted + "\n", encoding="ascii")
        print(f"Encrypted {source.name} -> {destination.relative_to(ROOT) if destination.is_relative_to(ROOT) else destination}")
        written += 1

    print(f"Created {written} encrypted file(s). Plaintext files were left in place locally.")
    print("Commit only the .enc files. Never commit the plaintext CSV or encryption key.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

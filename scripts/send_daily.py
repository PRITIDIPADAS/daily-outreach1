#!/usr/bin/env python3
"""Send at most 100 verified, one-time academic enquiries per rolling 24 hours."""
from __future__ import annotations

import base64
import csv
import io
import json
import os
import sys
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlparse

from cryptography.fernet import Fernet
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

import outreach

ROOT = Path(__file__).resolve().parents[1]
CONTACTS_ENC = ROOT / "private" / "contacts.csv.enc"
SUPPRESSION_ENC = ROOT / "private" / "do_not_contact.txt.enc"
STATE_ENC = ROOT / "private" / "state.json.enc"
SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.readonly",
]
MAX_PER_24H = 100
SECONDS_BETWEEN_MESSAGES = 15
SUBJECT = "Research mentorship request from a Bangladeshi student"


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def encrypt_text(plain_text: str, cipher: Fernet) -> str:
    return cipher.encrypt(plain_text.encode("utf-8")).decode("ascii")


def decrypt_text(path: Path, cipher: Fernet) -> str:
    token = path.read_text(encoding="ascii").strip()
    return cipher.decrypt(token.encode("ascii")).decode("utf-8")


def load_state(cipher: Fernet) -> dict:
    if not STATE_ENC.exists():
        return {"sent": {}, "blocked": []}
    try:
        value = json.loads(decrypt_text(STATE_ENC, cipher))
    except (ValueError, json.JSONDecodeError) as exc:
        raise RuntimeError("Encrypted sending state could not be read; refusing to send.") from exc
    if not isinstance(value, dict) or not isinstance(value.get("sent"), dict):
        raise RuntimeError("Sending state has an unexpected format; refusing to send.")
    value.setdefault("blocked", [])
    return value


def save_state(state: dict, cipher: Fernet) -> None:
    STATE_ENC.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, indent=2, sort_keys=True)
    STATE_ENC.write_text(encrypt_text(payload, cipher) + "\n", encoding="ascii")


def read_contacts(cipher: Fernet) -> list[dict[str, str]]:
    if not CONTACTS_ENC.is_file():
        raise FileNotFoundError("private/contacts.csv.enc is missing. Encrypt your local contacts.csv first.")
    source = io.StringIO(decrypt_text(CONTACTS_ENC, cipher))
    reader = csv.DictReader(source)
    required = {
        "record_id", "professor_name", "email", "title", "university",
        "faculty_interest", "source_url", "research_checked", "selected",
        "permission_checked", "permission_source_url", "status",
    }
    missing = required - set(reader.fieldnames or [])
    if missing:
        raise ValueError("Encrypted contacts CSV is missing columns: " + ", ".join(sorted(missing)))
    return [{key: (value or "").strip() for key, value in row.items()} for row in reader]


def read_suppression(cipher: Fernet) -> set[str]:
    if not SUPPRESSION_ENC.exists():
        return set()
    return {
        line.strip().casefold()
        for line in decrypt_text(SUPPRESSION_ENC, cipher).splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def secure_https_url(value: str) -> bool:
    parsed = urlparse(value.strip())
    return parsed.scheme == "https" and bool(parsed.netloc)


def approved(row: dict[str, str], suppressed: set[str], blocked: set[str]) -> bool:
    email = outreach.norm_email(row.get("email", ""))
    return (
        outreach.valid_email(email)
        and email not in suppressed
        and email not in blocked
        and row.get("status", "new").casefold() == "new"
        and row.get("selected", "no").casefold() == "yes"
        and row.get("research_checked", "no").casefold() == "yes"
        and row.get("permission_checked", "no").casefold() == "yes"
        and secure_https_url(row.get("source_url", ""))
        and secure_https_url(row.get("permission_source_url", ""))
        and bool(row.get("professor_name"))
        and bool(row.get("university"))
        and bool(row.get("faculty_interest"))
    )


def make_gmail_service():
    required_env = ["GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN", "GMAIL_SENDER", "CV_LINK"]
    missing = [name for name in required_env if not os.environ.get(name, "").strip()]
    if missing:
        raise RuntimeError("Missing GitHub Actions secrets: " + ", ".join(missing))
    credentials = Credentials(
        token=None,
        refresh_token=os.environ["GMAIL_REFRESH_TOKEN"].strip(),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["GMAIL_CLIENT_ID"].strip(),
        client_secret=os.environ["GMAIL_CLIENT_SECRET"].strip(),
        scopes=SCOPES,
    )
    credentials.refresh(Request())
    service = build("gmail", "v1", credentials=credentials, cache_discovery=False)
    profile = service.users().getProfile(userId="me").execute()
    actual_sender = profile.get("emailAddress", "").casefold()
    expected_sender = os.environ["GMAIL_SENDER"].strip().casefold()
    if actual_sender != expected_sender:
        raise RuntimeError(
            "Gmail OAuth account does not match GMAIL_SENDER. Check the account and secrets; refusing to send."
        )
    return service, actual_sender


def list_messages(service, query: str) -> list[dict]:
    messages: list[dict] = []
    page_token = None
    while True:
        response = service.users().messages().list(
            userId="me", q=query, maxResults=500, pageToken=page_token
        ).execute()
        messages.extend(response.get("messages", []))
        page_token = response.get("nextPageToken")
        if not page_token or len(messages) >= 1000:
            break
    return messages


def campaign_sent_last_24h(service) -> int:
    query = 'in:sent newer_than:1d subject:"' + SUBJECT + '"'
    return len(list_messages(service, query))


def has_any_prior_sent_message(service, email_address: str) -> bool:
    # Search the whole Sent folder, not only campaign messages: never contact an address twice.
    query = 'in:sent to:"' + email_address + '"'
    return bool(list_messages(service, query))


def parse_template(row: dict[str, str], cv_link: str) -> tuple[str, str]:
    rendered = outreach.render(row, cv_link)
    lines = rendered.splitlines()
    if not lines or not lines[0].casefold().startswith("subject:"):
        raise ValueError("The email template must begin with a Subject: line.")
    subject = lines[0].split(":", 1)[1].strip()
    body = "\n".join(lines[2:]).strip() if len(lines) > 2 else ""
    if subject != SUBJECT:
        raise ValueError("The template subject changed; update SUBJECT in send_daily.py before enabling the schedule.")
    if not body:
        raise ValueError("The email template body is empty.")
    return subject, body


def send_one(service, sender: str, recipient: str, subject: str, body: str) -> str:
    message = EmailMessage()
    message["To"] = recipient
    message["From"] = sender
    message["Subject"] = subject
    message.set_content(body)
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    response = service.users().messages().send(
        userId="me", body={"raw": raw}
    ).execute()
    return str(response.get("id", ""))


def main() -> int:
    outreach.load_local_env()
    key = os.environ.get("DATA_ENCRYPTION_KEY", "").strip()
    if not key:
        print("Missing DATA_ENCRYPTION_KEY GitHub Actions secret.", file=sys.stderr)
        return 2
    try:
        cipher = Fernet(key.encode("ascii"))
        state = load_state(cipher)
        contacts = read_contacts(cipher)
        suppressed = read_suppression(cipher)
        service, sender = make_gmail_service()
        rows, duplicate_count = outreach.deduplicate(contacts)
        sent_today = campaign_sent_last_24h(service)
        remaining = max(0, MAX_PER_24H - sent_today)
        blocked = {str(value).casefold() for value in state.get("blocked", [])}
        newly_sent = 0
        skipped = 0

        print("Unique contacts:", len(rows))
        print("Duplicate rows ignored:", duplicate_count)
        print("Suppressed addresses:", len(suppressed | blocked))
        print("Campaign emails already sent in the rolling 24-hour window:", sent_today)
        print("Remaining daily capacity:", remaining)

        for row in rows:
            if remaining <= 0:
                break
            email_address = outreach.norm_email(row.get("email", ""))
            if not approved(row, suppressed, blocked):
                skipped += 1
                continue
            if email_address in state["sent"]:
                skipped += 1
                continue

            # Gmail Sent is an independent duplicate guard if a previous run stopped before saving state.
            if has_any_prior_sent_message(service, email_address):
                state["sent"][email_address] = {
                    "sent_at": now_utc().isoformat(),
                    "kind": "preexisting",
                }
                save_state(state, cipher)
                skipped += 1
                continue

            subject, body = parse_template(row, os.environ.get("CV_LINK", ""))
            message_id = send_one(service, sender, email_address, subject, body)
            state["sent"][email_address] = {
                "sent_at": now_utc().isoformat(),
                "kind": "campaign",
                "message_id": message_id,
                "record_id": row.get("record_id", ""),
            }
            save_state(state, cipher)
            newly_sent += 1
            remaining -= 1
            print("Sent one approved enquiry. Campaign count this run:", newly_sent)
            if remaining > 0:
                time.sleep(SECONDS_BETWEEN_MESSAGES)

        print("New messages sent:", newly_sent)
        print("Contacts skipped or not eligible:", skipped)
        print("Each recipient is permanently recorded after the first send.")
        return 0
    except Exception as exc:
        # Do not print message content, recipient addresses, OAuth values, or the encrypted key.
        print("Sender stopped safely:", type(exc).__name__, str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

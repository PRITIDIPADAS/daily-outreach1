#!/usr/bin/env python3
"""Obtain a Gmail OAuth refresh token locally for GitHub Actions secrets."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.readonly",
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client_secret_file", help="Downloaded Google OAuth Desktop client JSON")
    parser.add_argument("--save-token", default=".gmail-token.json")
    args = parser.parse_args()

    client_path = Path(args.client_secret_file)
    if not client_path.is_file():
        parser.error(f"OAuth client file not found: {client_path}")

    flow = InstalledAppFlow.from_client_secrets_file(str(client_path), SCOPES)
    credentials = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    if not credentials.refresh_token:
        raise RuntimeError("Google did not return a refresh token. Revoke the test grant and authorize again.")

    token = {
        "client_id": credentials.client_id,
        "client_secret": credentials.client_secret,
        "refresh_token": credentials.refresh_token,
        "scopes": SCOPES,
    }
    Path(args.save_token).write_text(json.dumps(token, indent=2), encoding="utf-8")
    print("OAuth token saved locally to", args.save_token)
    print("Add these values as GitHub Actions repository secrets:")
    print("GMAIL_CLIENT_ID =", credentials.client_id)
    print("GMAIL_CLIENT_SECRET =", credentials.client_secret)
    print("GMAIL_REFRESH_TOKEN =", credentials.refresh_token)
    print("Never commit the token file or paste these values into an issue, chat, or public file.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

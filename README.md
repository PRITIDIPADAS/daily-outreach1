# Daily Research Outreach

A GitHub Actions workflow for sending individually personalized academic research enquiries to faculty members whose official pages or direct communications explicitly welcome relevant student/research enquiries.

The scheduled sender is off until you add the required encrypted contacts file and GitHub Actions secrets.

## Sending rules

- At most 100 messages in any rolling 24-hour window, checked against Gmail's Sent folder.
- Runs daily at 09:00 Bangladesh time (03:00 UTC), subject to GitHub Actions scheduling delays.
- Waits 15 seconds between successful sends.
- Sends at most one message to a recipient for the lifetime of the encrypted send history.
- Checks the Gmail Sent folder before sending, so a previous manual message or an interrupted earlier run also prevents a repeat.
- Requires selected=yes, research_checked=yes, permission_checked=yes, and valid HTTPS URLs for both the current faculty profile and the page showing the contact invitation.
- Skips duplicates, invalid addresses, non-new records, and addresses on the do-not-contact list.
- Never sends follow-ups. A reply, no reply, or decline does not trigger another message.

A public faculty email address by itself is not proof that unsolicited mentorship enquiries are welcome. Set permission_checked=yes only when the linked official page explicitly invites prospective students, research enquiries, or comparable contact, or when the professor has directly agreed to be contacted. Put that evidence page in permission_source_url.

## 1. Prepare the local contact file

Use Python 3.11 or newer. Install dependencies:

    python -m pip install -r requirements.txt

Copy the example schema if starting a new list:

    cp data/contacts.example.csv data/contacts.csv

Or import selected records from your local faculty Markdown file:

    python scripts/import_selected.py "/path/to/faculty_directory.md" --record-id 0001 --record-id 0002

The importer supports up to 10,000 selected IDs in one run. Imported rows always start with selected=no, research_checked=no, and permission_checked=no.

For each record, check the professor's current official profile and research. Then check whether the professor or institution explicitly welcomes relevant enquiries. Fill:

- source_url: HTTPS link to the current official faculty profile.
- research_checked: yes only after checking current affiliation and research.
- permission_checked: yes only after checking an invitation or direct permission to contact.
- permission_source_url: HTTPS link to the invitation/enquiry guidance.
- selected: yes only for a contact you have deliberately chosen.

Keep status as new for a first contact. Do not add someone who has declined or opted out.

## 2. Encrypt contacts before pushing

Generate a Fernet encryption key:

    python scripts/encrypt_data.py --generate-key

Copy the printed key into a GitHub Actions repository secret named DATA_ENCRYPTION_KEY. Do not put the key in the repository.

Set the same key locally and encrypt the contact files. On Windows PowerShell:

    $env:DATA_ENCRYPTION_KEY="PASTE_THE_KEY_HERE"
    python scripts/encrypt_data.py

On macOS/Linux:

    export DATA_ENCRYPTION_KEY="PASTE_THE_KEY_HERE"
    python scripts/encrypt_data.py

The command creates private/contacts.csv.enc and, if present, private/do_not_contact.txt.enc. The plaintext data/contacts.csv and data/do_not_contact.txt remain local and are ignored by Git. Commit and push only the .enc files.

To suppress an address, add it to the local data/do_not_contact.txt (one address per line), then rerun the encryption command and push the updated encrypted file.

## 3. Configure Gmail OAuth

Create a Google Cloud project, enable the Gmail API, and create an OAuth Desktop app client for the Google account you intend to send from. Download its client JSON locally. Do not commit that file.

Install the dependencies, then run:

    python scripts/authorize_gmail.py client_secret.json

Complete Google's sign-in and consent flow. The script prints the OAuth values and saves a local .gmail-token.json file. Add these as GitHub Actions repository secrets:

- GMAIL_CLIENT_ID
- GMAIL_CLIENT_SECRET
- GMAIL_REFRESH_TOKEN
- GMAIL_SENDER — the exact Gmail address authorized above.
- CV_LINK — your CV URL.
- DATA_ENCRYPTION_KEY — generated in step 2.

Never paste credentials into code, CSV files, issues, or commit messages. OAuth consent-screen settings and account policies are controlled by Google; keep the account authorized and check the workflow after the first test run.

## 4. Enable the schedule

Push the encrypted files and workflow to the repository's default branch. In GitHub, open Actions and enable workflows if prompted. The daily workflow runs at 09:00 Bangladesh time. You can also use Run workflow to test it; the same rolling 24-hour cap still applies.

The workflow commits only the updated encrypted send ledger. It never commits plaintext contact data, credentials, or generated message bodies.

## 5. Local preview and tests

To preview one eligible message locally:

    python scripts/outreach.py preview --email professor@example.edu

To see counts:

    python scripts/outreach.py stats

Run unit tests:

    python -m unittest discover -s tests -v

## Data columns

The CSV includes record_id, professor_name, email, title, major, university, faculty_interest, optional publication fields, source_url, research_checked, selected, permission_checked, permission_source_url, status, last_contacted, and notes.

## Important limitations

- This repository does not contain your real contact list, encryption key, Gmail OAuth credentials, or CV link.
- The code checks the URLs and review flags you provide; it cannot independently determine whether a page truly invites enquiries. You must read the page before setting permission_checked=yes.
- GitHub Actions schedules can start late. The Gmail Sent search enforces the rolling 24-hour maximum even if you manually trigger a run.
- The workflow stops on Gmail/API errors rather than trying to bypass account limits.

### Gmail OAuth caveat

This sender requests Gmail send access plus read-only Gmail access so it can check Sent for previously contacted addresses and enforce the rolling 24-hour limit. The code only queries Sent, but the read-only OAuth scope itself can grant broader mailbox read access. Use a dedicated outreach Gmail account rather than an inbox containing private personal mail. Google classifies gmail.send as sensitive and gmail.readonly as restricted. Google's current OAuth documentation says an external app left in Testing receives Gmail-scope refresh tokens that expire after 7 days. Google's personal-use exception can avoid the normal app-verification requirement when only you use the app, but it does not remove the 7-day Testing-token expiry. For a long-running schedule, check the production publishing and verification requirements or expect to re-authorize weekly.

Official Google documentation: https://developers.google.com/workspace/gmail/api/auth/scopes and https://developers.google.com/identity/protocols/oauth2#expiration

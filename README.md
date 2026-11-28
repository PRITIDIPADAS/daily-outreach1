# Daily Research Outreach

A local, review-first helper for preparing individual academic research enquiries.

## Operating boundary

This project prepares drafts only. It does not connect to Gmail, send email, store mail passwords, or run unattended campaigns. It has no SMTP/Gmail sender and no scheduled sending workflow. A person must check and send each message manually.

It is not a bulk cold-email tool. The local review queue is capped at five contacts at a time.

## What it does

- Imports no more than five explicitly chosen record IDs from your local faculty Markdown file at a time.
- Creates a private local CSV with name, email, role, major/programme, university, faculty interest, and source publication details.
- Starts each imported record as unselected and unverified.
- Requires a manual research check and deliberate selection before showing a draft.
- Removes duplicate addresses from the review queue and respects the local do-not-contact list.
- Personalizes a plain-text draft for one professor at a time.
- Keeps source contact lists, generated CSVs, personal CV links, and drafts out of Git.

## Privacy

This GitHub repository is public. Do not commit contact lists, personal notes, CV URLs, Gmail credentials, or drafts. The real data/contacts.csv is ignored by Git. Keep the original faculty directory on your computer and import only a handful of records you have personally chosen.

## Quick start

Requires Python 3.11 or newer. No third-party packages are needed.

    cp .env.example .env
    # Add your CV link to .env locally.

    python scripts/import_selected.py "/path/to/faculty_research_paper_topics_2962 (1).md" --record-id 0003 --record-id 0016
    python scripts/outreach.py stats

Each import is limited to five chosen record IDs. Imported records start with selected=no and research_checked=no. Open data/contacts.csv, verify the professor's current official faculty page and research, then change both fields to yes only when the record is accurate and worth contacting.

To render one message:

    python scripts/outreach.py preview --email professor@example.edu

The preview is printed to your terminal only. It is not sent. Review the wording and the research details before manually sending it from your own mail client.

## CSV

The local CSV has these columns:

record_id, professor_name, email, title, major, university, faculty_interest, paper_title, paper_topic, publication_status, personalization_source, source_url, research_checked, selected, status, last_contacted, notes.

The source Markdown says many publication records were not individually verified. The tool does not treat an academic area as proof of a specific paper. It only uses a paper topic in the personalized sentence when you explicitly mark its source as verified.

## Opt-outs and suppression

Keep declined or opt-out addresses in data/do_not_contact.txt, one address per line. The preview tool will refuse suppressed addresses. Do not contact someone again after they decline or ask not to receive follow-ups.

## Checks

    python -m unittest discover -s tests -v

GitHub Actions runs tests only. It does not access Gmail or send messages.

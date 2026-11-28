# Daily Research Outreach

A local, review-first helper for preparing thoughtful one-to-one academic research enquiries.

## Important operating boundary

This repository does **not** send email, connect to Gmail, store app passwords, or run unattended email campaigns. It deliberately has no SMTP/Gmail sending code and no scheduled workflow that sends messages. Every message is a draft preview that a person must inspect and send individually from their own mail client.

It is not designed for bulk or automated cold-email delivery. A small daily review queue is a planning aid, not a sending quota.

## What it does

- Imports faculty records from the Markdown format used by `faculty_research_paper_topics_2962 (1).md`.
- Builds a CSV with email, professor, role/title, department or programme, academic area, university, and any individually identified publication topic.
- Clearly distinguishes a verified paper topic from an academic area copied from the source directory.
- Deduplicates email addresses and excludes addresses in the local do-not-contact file.
- Renders one personalized plain-text draft at a time for human review.
- Keeps source contact lists, generated contact CSVs, personal CV links, and draft outputs out of Git.

## Privacy first

The repository is public. Do **not** commit faculty email lists, personal notes, your CV URL, Gmail credentials, or generated drafts. The importer writes `data/contacts.csv`, which is ignored by Git. Keep the source Markdown file on your own computer.

## Quick start

Requires Python 3.11 or newer. No third-party packages are required.

```bash
python scripts/import_markdown.py "/path/to/faculty_research_paper_topics_2962 (1).md"
python scripts/outreach.py stats
python scripts/outreach.py preview --email professor@example.edu
```

The importer creates `data/contacts.csv`. Add only carefully selected records you intend to contact. A record needs an accurate name, correct institutional affiliation, and a relevant personalization basis before you draft a message.

Copy `.env.example` to `.env` and add your CV link locally. The CV link is not committed to this repository.

## CSV fields

`contacts.csv` includes: `record_id`, `professor_name`, `email`, `title`, `role`, `department_programme`, `major`, `university`, `academic_area`, `paper_title`, `paper_topic`, `publication_year`, `publication_status`, `personalization_basis`, `source_url`, `outreach_status`, `last_contacted`, and `notes`.

The source document says many publication matches were not individually verified. The tool therefore does not invent paper topics: where no paper match is confirmed, it uses the source's academic area and labels it accordingly.

## Draft review

```bash
python scripts/outreach.py preview --email professor@example.edu
```

This prints one message to the terminal. It does not send it. Use the details in the preview to manually write and send a message only after checking that the professor's current work genuinely matches the personalization line. Do not reuse a draft unchanged across unrelated faculty.

The draft includes a polite opt-out sentence. If someone declines, replies that they do not wish to be contacted, or asks not to receive follow-ups, add the address to `data/do_not_contact.txt` immediately.

## Local files

- `source_contacts/`: keep original source documents here locally (ignored by Git).
- `data/contacts.csv`: generated contact table (ignored by Git).
- `data/do_not_contact.txt`: suppression list (ignored by Git).
- `drafts/`: local previews only (ignored by Git).

## Checks

```bash
python -m unittest discover -s tests -v
```

GitHub Actions runs tests only. It does not send messages or access your Gmail account.

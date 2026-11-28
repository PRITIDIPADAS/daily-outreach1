import csv
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import outreach
from import_selected import append_selected, MAX_RECORDS


class OutreachTests(unittest.TestCase):
    def row(self, **extra):
        base = {
            "record_id": "x1",
            "professor_name": "A Professor",
            "email": "prof@example.edu",
            "title": "Professor",
            "major": "Biomedical Engineering",
            "university": "Example University",
            "faculty_interest": "low-cost biosensors",
            "paper_topic": "",
            "personalization_source": "faculty profile",
            "source_url": "https://example.edu/faculty/a-professor",
            "research_checked": "yes",
            "selected": "yes",
            "permission_checked": "yes",
            "permission_source_url": "https://example.edu/prospective-students/research-enquiries",
            "status": "new",
        }
        base.update(extra)
        return base

    def test_suppressed_contact_is_not_eligible(self):
        self.assertFalse(outreach.eligible(self.row(), {"prof@example.edu"}))

    def test_unreviewed_contact_is_not_eligible(self):
        self.assertFalse(outreach.eligible(self.row(research_checked="no"), set()))

    def test_unselected_contact_is_not_eligible(self):
        self.assertFalse(outreach.eligible(self.row(selected="no"), set()))

    def test_contact_without_invitation_check_is_not_eligible(self):
        self.assertFalse(outreach.eligible(self.row(permission_checked="no"), set()))

    def test_contact_without_invitation_source_is_not_eligible(self):
        self.assertFalse(outreach.eligible(self.row(permission_source_url=""), set()))

    def test_non_https_invitation_source_is_not_eligible(self):
        self.assertFalse(outreach.eligible(self.row(permission_source_url="http://example.edu/contact"), set()))

    def test_bad_email_is_not_eligible(self):
        self.assertFalse(outreach.eligible(self.row(email="bad address"), set()))

    def test_duplicate_emails_are_removed(self):
        rows, count = outreach.deduplicate([
            self.row(),
            self.row(record_id="x2", email="PROF@example.edu"),
        ])
        self.assertEqual(len(rows), 1)
        self.assertEqual(count, 1)

    def test_preview_uses_profile_and_cv_link(self):
        body = outreach.render(self.row(), "https://drive.google.com/example")
        self.assertIn("Example University", body)
        self.assertIn("low-cost biosensors", body)
        self.assertIn("https://drive.google.com/example", body)
        self.assertIn('please reply "no"', body)

    def test_verified_topic_only_when_source_marked_verified(self):
        row = self.row(
            paper_topic="wearable optical sensors",
            personalization_source="verified paper",
        )
        self.assertIn("wearable optical sensors", outreach.personalization(row))
        row["personalization_source"] = "faculty profile"
        self.assertNotIn("wearable optical sensors", outreach.personalization(row))

    def test_imported_record_starts_unselected_and_unverified(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.md"
            output = Path(tmp) / "contacts.csv"
            source_text = "\n".join([
                "### 0001. Test Professor",
                "",
                "**Institution:** Example University",
                "**Email:** test.prof@example.edu",
                "**Listed role:** Professor",
                "**Department or programme:** Mechanical Engineering",
                "**Academic area in contact source:** Energy systems",
                "**Publication check:** No individual paper was confidently verified",
                "**Paper title:** Not verified",
                "**Paper topic:** Not established from a paper source",
                "",
                "---",
            ])
            source.write_text(source_text, encoding="utf-8")
            added, skipped = append_selected(source, ["0001"], output)
            self.assertEqual((added, skipped), (1, []))
            with output.open(newline="", encoding="utf-8") as handle:
                imported = next(csv.DictReader(handle))
            self.assertEqual(imported["email"], "test.prof@example.edu")
            self.assertEqual(imported["selected"], "no")
            self.assertEqual(imported["research_checked"], "no")
            self.assertEqual(imported["permission_checked"], "no")
            self.assertEqual(imported["permission_source_url"], "")
            self.assertEqual(imported["university"], "Example University")

    def test_importer_rejects_more_than_supported_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.md"
            source.write_text("", encoding="utf-8")
            with self.assertRaises(ValueError):
                append_selected(source, ["0001"] * (MAX_RECORDS + 1), Path(tmp) / "contacts.csv")


if __name__ == "__main__":
    unittest.main()

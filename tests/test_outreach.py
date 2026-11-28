import csv
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import outreach
from import_selected import append_selected


class OutreachTests(unittest.TestCase):
    def row(self, **extra):
        base = {
            "record_id": "x1", "professor_name": "A Professor", "email": "prof@example.edu",
            "title": "Professor", "major": "Biomedical Engineering", "university": "Example University",
            "faculty_interest": "low-cost biosensors", "paper_topic": "", "personalization_source": "faculty profile",
            "research_checked": "yes", "selected": "yes", "status": "new", "last_contacted": "", "notes": ""
        }
        base.update(extra)
        return base

    def test_suppressed_contact_is_not_eligible(self):
        self.assertFalse(outreach.eligible(self.row(), {"prof@example.edu"}))

    def test_unreviewed_contact_is_not_eligible(self):
        self.assertFalse(outreach.eligible(self.row(research_checked="no"), set()))

    def test_unselected_contact_is_not_eligible(self):
        self.assertFalse(outreach.eligible(self.row(selected="no"), set()))

    def test_duplicate_emails_are_removed(self):
        rows, count = outreach.deduplicate([self.row(), self.row(record_id="x2", email="PROF@example.edu")])
        self.assertEqual(len(rows), 1)
        self.assertEqual(count, 1)

    def test_preview_uses_profile_and_cv_link(self):
        body = outreach.render(self.row(), "https://drive.google.com/example")
        self.assertIn("Example University", body)
        self.assertIn("low-cost biosensors", body)
        self.assertIn("https://drive.google.com/example", body)
        self.assertIn('please reply "no"', body)

    def test_verified_topic_only_when_source_marked_verified(self):
        row = self.row(paper_topic="wearable optical sensors", personalization_source="verified paper")
        self.assertIn("wearable optical sensors", outreach.personalization(row))
        row["personalization_source"] = "faculty profile"
        self.assertNotIn("wearable optical sensors", outreach.personalization(row))

    def test_imported_record_starts_unselected_and_unverified(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.md"
            output = Path(tmp) / "contacts.csv"
            source.write_text(
                "### 0001. Test Professor\\n\\n"
                "**Institution:** Example University\\n"
                "**Email:** test.prof@example.edu\\n"
                "**Listed role:** Professor\\n"
                "**Department or programme:** Mechanical Engineering\\n"
                "**Academic area in contact source:** Energy systems\\n"
                "**Publication check:** No individual paper was confidently verified\\n"
                "**Paper title:** Not verified\\n"
                "**Paper topic:** Not established from a paper source\\n",
                encoding="utf-8",
            )
            added, skipped = append_selected(source, ["0001"], output)
            self.assertEqual((added, skipped), (1, []))
            with output.open(newline="", encoding="utf-8") as handle:
                row = next(csv.DictReader(handle))
            self.assertEqual(row["email"], "test.prof@example.edu")
            self.assertEqual(row["selected"], "no")
            self.assertEqual(row["research_checked"], "no")

    def test_importer_rejects_more_than_five_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.md"
            source.write_text("", encoding="utf-8")
            with self.assertRaises(ValueError):
                append_selected(source, ["0001"] * 6, Path(tmp) / "contacts.csv")


if __name__ == "__main__":
    unittest.main()

import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from excel_exporter import upsert_interview
from models import InterviewRecord


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "excels" / "interview_profiles_template.xlsx"


class ExcelExporterTests(unittest.TestCase):
    def test_appends_then_updates_the_same_source_without_duplication(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "profiles.xlsx"
            transcript = Path(folder) / "audio_transcripts" / "interview_000001_transcript.txt"
            transcript.parent.mkdir()
            transcript.write_text("transcript", encoding="utf-8")

            first_id = upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview_1.mp3", {"First Name": "Daniel"}),
                transcript,
            )
            second_id = upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview_1.mp3", {"First Name": "Dan"}),
                transcript,
            )

            workbook = load_workbook(output)
            sheet = workbook["Interviews"]
            self.assertEqual((first_id, second_id), (1, 1))
            self.assertEqual(sheet.max_row, 2)
            self.assertEqual(sheet["L2"].value, "Dan")
            self.assertEqual(sheet["B2"].value, "interview_1.mp3")

    def test_allocates_sequential_ids_and_relative_transcript_links(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "excels" / "profiles.xlsx"
            first_transcript = root / "audio_transcripts" / "interview_000001_transcript.txt"
            second_transcript = root / "audio_transcripts" / "interview_000002_transcript.txt"
            first_transcript.parent.mkdir()
            first_transcript.write_text("one", encoding="utf-8")
            second_transcript.write_text("two", encoding="utf-8")

            first_id = upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview_1.mp3", {}),
                first_transcript,
            )
            second_id = upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview_2.mp3", {}),
                second_transcript,
            )

            workbook = load_workbook(output)
            sheet = workbook["Interviews"]
            self.assertEqual((first_id, second_id), (1, 2))
            self.assertEqual(
                sheet["C3"].hyperlink.target,
                "../audio_transcripts/interview_000002_transcript.txt",
            )

    def test_rejects_an_unknown_answer_header(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "Unknown workbook field"):
                upsert_interview(
                    TEMPLATE,
                    Path(folder) / "profiles.xlsx",
                    InterviewRecord("interview.mp3", {"Made Up Field": "value"}),
                    Path(folder) / "transcript.txt",
                )


if __name__ == "__main__":
    unittest.main()

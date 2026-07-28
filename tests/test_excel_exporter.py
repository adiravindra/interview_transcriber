import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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
            self.addCleanup(workbook.close)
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
            self.addCleanup(workbook.close)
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

    def test_rejects_protected_metadata_answer_keys_without_creating_a_workbook(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "profiles.xlsx"

            with self.assertRaisesRegex(ValueError, "Protected workbook field"):
                upsert_interview(
                    TEMPLATE,
                    output,
                    InterviewRecord("interview.mp3", {"Source Audio": "other.mp3"}),
                    Path(folder) / "transcript.txt",
                )

            self.assertFalse(output.exists())

    def test_rejects_a_template_with_an_altered_approved_header(self):
        with tempfile.TemporaryDirectory() as folder:
            template = Path(folder) / "altered-template.xlsx"
            shutil.copyfile(TEMPLATE, template)
            workbook = load_workbook(template)
            workbook["Interviews"]["D1"] = "Altered Database Name"
            workbook.save(template)
            workbook.close()

            with self.assertRaisesRegex(ValueError, "approved (119 headers|template)"):
                upsert_interview(
                    template,
                    Path(folder) / "profiles.xlsx",
                    InterviewRecord("interview.mp3", {}),
                    Path(folder) / "transcript.txt",
                )

    def test_rejects_a_template_with_only_a_workbook_setting_changed(self):
        with tempfile.TemporaryDirectory() as folder:
            template = Path(folder) / "altered-template.xlsx"
            output = Path(folder) / "profiles.xlsx"
            shutil.copyfile(TEMPLATE, template)
            workbook = load_workbook(template)
            sheet = workbook["Interviews"]
            sheet.sheet_view.showGridLines = not bool(sheet.sheet_view.showGridLines)
            workbook.save(template)
            workbook.close()

            with self.assertRaisesRegex(ValueError, "approved template"):
                upsert_interview(
                    template,
                    output,
                    InterviewRecord("interview.mp3", {}),
                    Path(folder) / "transcript.txt",
                )

            self.assertFalse(output.exists())

    def test_rejects_an_output_workbook_with_an_altered_schema(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "profiles.xlsx"
            upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview.mp3", {}),
                Path(folder) / "transcript.txt",
            )
            workbook = load_workbook(output)
            workbook["Interviews"]["D1"] = "Altered Database Name"
            workbook.save(output)
            workbook.close()

            with self.assertRaisesRegex(ValueError, "approved 119 headers"):
                upsert_interview(
                    TEMPLATE,
                    output,
                    InterviewRecord("interview-2.mp3", {}),
                    Path(folder) / "transcript.txt",
                )

    def test_update_clears_omitted_profile_values(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "profiles.xlsx"
            transcript = Path(folder) / "transcript.txt"
            upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord(
                    "interview.mp3",
                    {"First Name": "Daniel", "Last Name": "Fernandez"},
                ),
                transcript,
            )
            upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview.mp3", {"First Name": "Dan"}),
                transcript,
            )

            workbook = load_workbook(output)
            self.addCleanup(workbook.close)
            self.assertEqual(workbook["Interviews"]["L2"].value, "Dan")
            self.assertIsNone(workbook["Interviews"]["N2"].value)

    def test_preserves_template_style_width_frozen_panes_and_sheet_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "profiles.xlsx"
            template_workbook = load_workbook(TEMPLATE)
            self.addCleanup(template_workbook.close)
            template_sheet = template_workbook["Interviews"]
            expected_style = template_sheet["L2"]._style
            expected_width = template_sheet.column_dimensions["L"].width
            expected_frozen_panes = template_sheet.freeze_panes
            expected_gridlines = template_sheet.sheet_view.showGridLines

            upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview.mp3", {"First Name": "Daniel"}),
                Path(folder) / "transcript.txt",
            )

            workbook = load_workbook(output)
            self.addCleanup(workbook.close)
            sheet = workbook["Interviews"]
            self.assertEqual(sheet["L2"]._style, expected_style)
            self.assertEqual(sheet.column_dimensions["L"].width, expected_width)
            self.assertEqual(sheet.freeze_panes, expected_frozen_panes)
            self.assertEqual(sheet.sheet_view.showGridLines, expected_gridlines)

    def test_atomic_save_failure_preserves_existing_workbook_without_temp_files(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "profiles.xlsx"
            transcript = Path(folder) / "transcript.txt"
            upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview.mp3", {"First Name": "Original"}),
                transcript,
            )

            with patch("excel_exporter.os.replace", side_effect=OSError("replace failed")):
                with self.assertRaisesRegex(OSError, "replace failed"):
                    upsert_interview(
                        TEMPLATE,
                        output,
                        InterviewRecord("interview.mp3", {"First Name": "Changed"}),
                        transcript,
                    )

            workbook = load_workbook(output)
            self.addCleanup(workbook.close)
            self.assertEqual(workbook["Interviews"]["L2"].value, "Original")
            self.assertEqual(list(Path(folder).glob("*.xlsx")), [output])

    def test_workbook_save_failure_preserves_existing_workbook_without_temp_files(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "profiles.xlsx"
            transcript = Path(folder) / "transcript.txt"
            upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview.mp3", {"First Name": "Original"}),
                transcript,
            )

            with patch(
                "openpyxl.workbook.workbook.Workbook.save",
                side_effect=OSError("save failed"),
            ):
                with self.assertRaisesRegex(OSError, "save failed"):
                    upsert_interview(
                        TEMPLATE,
                        output,
                        InterviewRecord("interview.mp3", {"First Name": "Changed"}),
                        transcript,
                    )

            workbook = load_workbook(output)
            self.addCleanup(workbook.close)
            self.assertEqual(workbook["Interviews"]["L2"].value, "Original")
            self.assertEqual(list(Path(folder).glob("*.xlsx")), [output])


if __name__ == "__main__":
    unittest.main()

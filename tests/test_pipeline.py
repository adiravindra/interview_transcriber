import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

from models import TranscriptSegment
from pipeline import discover_audio_files, render_transcript, run_pipeline


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "excels" / "interview_profiles_template.xlsx"


def value_for_header(sheet, row: int, header: str):
    headers = tuple(cell.value for cell in sheet[1])
    return sheet.cell(row, headers.index(header) + 1).value


class PipelineTests(unittest.TestCase):
    def test_discovers_supported_audio_in_stable_case_insensitive_order(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("b.MP3", "A.wav", "notes.txt"):
                (root / name).touch()

            self.assertEqual(
                tuple(path.name for path in discover_audio_files(root)),
                ("A.wav", "b.MP3"),
            )

    def test_rejects_missing_unsupported_and_empty_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            unsupported = root / "notes.txt"
            unsupported.touch()

            with self.assertRaisesRegex(FileNotFoundError, "does not exist"):
                discover_audio_files(root / "missing.mp3")
            with self.assertRaisesRegex(ValueError, "Unsupported audio file"):
                discover_audio_files(unsupported)
            with self.assertRaisesRegex(ValueError, "No supported audio files found"):
                discover_audio_files(root)

    def test_renders_timestamped_transcript(self):
        text = render_transcript(
            (
                TranscriptSegment(0.0, 1.25, "Good morning."),
                TranscriptSegment(61.5, 64.0, "How old are you? 42."),
            )
        )

        self.assertEqual(
            text,
            "[00:00.000 - 00:01.250] Good morning.\n"
            "[01:01.500 - 01:04.000] How old are you? 42.\n",
        )

    def test_runs_two_inputs_and_creates_rows_and_transcripts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            audio_dir = root / "audio"
            audio_dir.mkdir()
            (audio_dir / "interview_2.mp3").touch()
            (audio_dir / "interview_1.mp3").touch()
            workbook_path = root / "excels" / "profiles.xlsx"
            transcript_dir = root / "audio_transcripts"

            def fake_transcribe(path):
                age = "42" if path.name == "interview_1.mp3" else "51"
                return (TranscriptSegment(0.0, 2.0, f"How old are you? {age}."),)

            ids = run_pipeline(
                audio_dir, workbook_path, TEMPLATE, transcript_dir, fake_transcribe
            )

            self.assertEqual(ids, (1, 2))
            self.assertTrue((transcript_dir / "interview_000001_transcript.txt").exists())
            workbook = load_workbook(workbook_path)
            self.addCleanup(workbook.close)
            sheet = workbook["Interviews"]
            self.assertEqual(sheet["B2"].value, "interview_1.mp3")
            self.assertEqual(sheet["B3"].value, "interview_2.mp3")
            self.assertEqual(
                (value_for_header(sheet, 2, "Age"), value_for_header(sheet, 3, "Age")),
                (42, 51),
            )

    def test_repeat_run_updates_existing_rows_and_transcripts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "interview.mp3"
            source.touch()
            workbook_path = root / "profiles.xlsx"
            transcript_dir = root / "transcripts"

            def first_transcribe(_path):
                return (TranscriptSegment(0, 1, "How old are you? 42."),)

            def second_transcribe(_path):
                return (TranscriptSegment(0, 1, "How old are you? 43."),)

            self.assertEqual(
                run_pipeline(source, workbook_path, TEMPLATE, transcript_dir, first_transcribe),
                (1,),
            )
            self.assertEqual(
                run_pipeline(source, workbook_path, TEMPLATE, transcript_dir, second_transcribe),
                (1,),
            )
            workbook = load_workbook(workbook_path)
            self.addCleanup(workbook.close)
            self.assertEqual(workbook["Interviews"].max_row, 2)
            self.assertEqual(value_for_header(workbook["Interviews"], 2, "Age"), 43)
            self.assertIn("43", (transcript_dir / "interview_000001_transcript.txt").read_text())

    def test_failed_transcript_replace_preserves_existing_transcript(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "interview.mp3"
            source.touch()
            transcript_dir = root / "transcripts"
            transcript_dir.mkdir()
            transcript = transcript_dir / "interview_000001_transcript.txt"
            transcript.write_text("original", encoding="utf-8")

            with patch("pipeline.os.replace", side_effect=OSError("replace failed")):
                with self.assertRaisesRegex(OSError, "replace failed"):
                    run_pipeline(
                        source,
                        root / "profiles.xlsx",
                        TEMPLATE,
                        transcript_dir,
                        lambda _path: (TranscriptSegment(0, 1, "How old are you? 42."),),
                    )

            self.assertEqual(transcript.read_text(encoding="utf-8"), "original")
            self.assertEqual(list(transcript_dir.glob("*.tmp")), [])

    def test_rejects_an_exporter_id_mismatch_without_reporting_success(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "interview.mp3"
            source.touch()

            with (
                patch("pipeline.resolve_interview_id", return_value=7),
                patch("pipeline.upsert_interview", return_value=8),
            ):
                with self.assertRaisesRegex(
                    RuntimeError,
                    "Resolved interview ID 7 did not match upserted ID 8",
                ):
                    run_pipeline(
                        source,
                        root / "profiles.xlsx",
                        TEMPLATE,
                        root / "transcripts",
                        lambda _path: (TranscriptSegment(0, 1, "No questions asked."),),
                    )


if __name__ == "__main__":
    unittest.main()

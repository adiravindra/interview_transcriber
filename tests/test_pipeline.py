import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

from models import ConsolidatedAnswer, ExtractionObservation, TranscriptSegment
from pipeline import discover_audio_files, render_transcript, run_pipeline


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "excels" / "interview_profiles_template.xlsx"


def value_for_header(sheet, row: int, header: str):
    headers = tuple(cell.value for cell in sheet[1])
    return sheet.cell(row, headers.index(header) + 1).value


class FakeExtractor:
    model_name = "fake-structured-model"

    def __init__(self):
        self.received_chunks = []

    def extract(self, chunks):
        self.received_chunks.append(chunks)
        age = 51 if "51" in "".join(chunk.text for chunk in chunks) else 42
        evidence = str(age)
        observation = ExtractionObservation(
            field="Age",
            value=age,
            question_evidence="How old are you?",
            evidence=evidence,
            question_segment_ids=(1,),
            segment_ids=(1,),
            confidence="high",
        )
        answer = ConsolidatedAnswer(
            field="Age",
            value=age,
            question_evidence="How old are you?",
            evidence=evidence,
            question_segment_ids=(1,),
            segment_ids=(1,),
            supporting_observation_ids=(1,),
            confidence="high",
        )
        return ((observation,),), (answer,)

    @staticmethod
    def answers_to_mapping(answers):
        return {answer.field: answer.value for answer in answers}


class FailingExtractor(FakeExtractor):
    def extract(self, chunks):
        raise RuntimeError("Groq unavailable")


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
                TranscriptSegment(61.5, 64.0, "I am 42."),
            )
        )

        self.assertEqual(
            text,
            "[00:00.000 - 00:01.250] Good morning.\n"
            "[01:01.500 - 01:04.000] I am 42.\n",
        )

    def test_runs_two_inputs_and_writes_transcript_json_and_workbook(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            audio_dir = root / "audio"
            audio_dir.mkdir()
            (audio_dir / "interview_2.mp3").touch()
            (audio_dir / "interview_1.mp3").touch()
            workbook_path = root / "excels" / "profiles.xlsx"
            transcript_dir = root / "audio_transcripts"
            extractor = FakeExtractor()

            def fake_transcribe(path):
                age = "42" if path.name == "interview_1.mp3" else "51"
                return (TranscriptSegment(0.0, 2.0, f"I am {age}."),)

            ids = run_pipeline(
                audio_dir,
                workbook_path,
                TEMPLATE,
                transcript_dir,
                fake_transcribe,
                extractor,
                chunk_characters=100,
                chunk_overlap=0,
            )

            self.assertEqual(ids, (1, 2))
            self.assertEqual(len(extractor.received_chunks), 2)
            for interview_id in ids:
                stem = transcript_dir / f"interview_{interview_id:06d}"
                self.assertTrue(stem.with_name(stem.name + "_transcript.txt").exists())
                chunks_path = stem.with_name(stem.name + "_extraction_chunks.json")
                profile_path = stem.with_name(stem.name + "_profile.json")
                self.assertTrue(chunks_path.exists())
                self.assertTrue(profile_path.exists())
                chunks_json = json.loads(chunks_path.read_text(encoding="utf-8"))
                profile_json = json.loads(profile_path.read_text(encoding="utf-8"))
                self.assertEqual(chunks_json["model"], "fake-structured-model")
                self.assertEqual(profile_json["answers"][0]["field"], "Age")
                self.assertNotIn("api_key", chunks_json)

            workbook = load_workbook(workbook_path)
            self.addCleanup(workbook.close)
            sheet = workbook["Interviews"]
            self.assertEqual(sheet["B2"].value, "interview_1.mp3")
            self.assertEqual(sheet["B3"].value, "interview_2.mp3")
            self.assertEqual(
                (value_for_header(sheet, 2, "Age"), value_for_header(sheet, 3, "Age")),
                (42, 51),
            )
            self.assertIsNone(value_for_header(sheet, 2, "First Name"))

    def test_repeat_run_overwrites_artifacts_and_updates_one_row(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "interview.mp3"
            source.touch()
            workbook_path = root / "profiles.xlsx"
            transcript_dir = root / "transcripts"
            extractor = FakeExtractor()

            run_pipeline(
                source,
                workbook_path,
                TEMPLATE,
                transcript_dir,
                lambda _path: (TranscriptSegment(0, 1, "I am 42."),),
                extractor,
            )
            run_pipeline(
                source,
                workbook_path,
                TEMPLATE,
                transcript_dir,
                lambda _path: (TranscriptSegment(0, 1, "I am 51."),),
                extractor,
            )

            workbook = load_workbook(workbook_path)
            self.addCleanup(workbook.close)
            self.assertEqual(workbook["Interviews"].max_row, 2)
            self.assertEqual(value_for_header(workbook["Interviews"], 2, "Age"), 51)
            profile = json.loads(
                (transcript_dir / "interview_000001_profile.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(profile["answers"][0]["value"], 51)

    def test_extraction_failure_does_not_modify_an_existing_workbook(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "interview.mp3"
            source.touch()
            workbook_path = root / "profiles.xlsx"
            transcript_dir = root / "transcripts"
            run_pipeline(
                source,
                workbook_path,
                TEMPLATE,
                transcript_dir,
                lambda _path: (TranscriptSegment(0, 1, "I am 42."),),
                FakeExtractor(),
            )
            prior_workbook = workbook_path.read_bytes()

            with self.assertRaisesRegex(RuntimeError, "Groq unavailable"):
                run_pipeline(
                    source,
                    workbook_path,
                    TEMPLATE,
                    transcript_dir,
                    lambda _path: (TranscriptSegment(0, 1, "I am 51."),),
                    FailingExtractor(),
                )

            self.assertEqual(workbook_path.read_bytes(), prior_workbook)

    def test_failed_json_replace_preserves_prior_json_and_workbook(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "interview.mp3"
            source.touch()
            workbook_path = root / "profiles.xlsx"
            transcript_dir = root / "transcripts"
            extractor = FakeExtractor()
            run_pipeline(
                source,
                workbook_path,
                TEMPLATE,
                transcript_dir,
                lambda _path: (TranscriptSegment(0, 1, "I am 42."),),
                extractor,
            )
            chunks_path = transcript_dir / "interview_000001_extraction_chunks.json"
            prior_json = chunks_path.read_bytes()
            prior_workbook = workbook_path.read_bytes()
            real_replace = os.replace

            def fail_json_replace(source_path, destination_path):
                if str(destination_path).endswith("_extraction_chunks.json"):
                    raise OSError("replace failed")
                return real_replace(source_path, destination_path)

            with patch("pipeline.os.replace", side_effect=fail_json_replace):
                with self.assertRaisesRegex(OSError, "replace failed"):
                    run_pipeline(
                        source,
                        workbook_path,
                        TEMPLATE,
                        transcript_dir,
                        lambda _path: (TranscriptSegment(0, 1, "I am 51."),),
                        extractor,
                    )

            self.assertEqual(chunks_path.read_bytes(), prior_json)
            self.assertEqual(workbook_path.read_bytes(), prior_workbook)
            self.assertEqual(list(transcript_dir.glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()

import contextlib
import io
import unittest

from main import build_parser, main


class MainTests(unittest.TestCase):
    def test_parser_uses_documented_defaults(self):
        args = build_parser().parse_args(["Interview_audios", "profiles.xlsx"])

        self.assertEqual(args.template, "excels/interview_profiles_template.xlsx")
        self.assertEqual(args.transcript_dir, "audio_transcripts")
        self.assertEqual(args.model, "small.en")
        self.assertEqual(args.device, "cpu")
        self.assertEqual(args.compute_type, "int8")

    def test_returns_zero_after_pipeline_success(self):
        calls = []

        def fake_pipeline(**kwargs):
            calls.append(kwargs)
            return (1, 2)

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(
                ["Interview_audios", "excels/interview_profiles.xlsx"],
                pipeline_runner=fake_pipeline,
            )

        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(output.getvalue(), "Processed interview ID 1\nProcessed interview ID 2\n")
        self.assertEqual(calls[0]["input_path"], "Interview_audios")
        self.assertEqual(calls[0]["workbook_path"], "excels/interview_profiles.xlsx")
        self.assertEqual(calls[0]["transcribe"].__self__._model_name, "small.en")

    def test_returns_two_for_a_user_input_error(self):
        def fake_pipeline(**kwargs):
            raise ValueError("No supported audio files found")

        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = main(
                ["empty", "profiles.xlsx"],
                pipeline_runner=fake_pipeline,
            )

        self.assertEqual(code, 2)
        self.assertEqual(errors.getvalue(), "error: No supported audio files found\n")


if __name__ == "__main__":
    unittest.main()

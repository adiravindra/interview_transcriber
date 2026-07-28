import contextlib
import io
import unittest
from unittest.mock import patch

from main import build_parser, main


class FakeTranscriber:
    def __init__(self, model_name, device, compute_type):
        self.model_name = model_name
        self.device = device
        self.compute_type = compute_type

    def transcribe(self, _path):
        return ()


class FakeExtractor:
    def __init__(self, profile_headers, model_name, max_retries):
        self.profile_headers = tuple(profile_headers)
        self.model_name = model_name
        self.max_retries = max_retries


class MainTests(unittest.TestCase):
    def test_parser_uses_gpu_groq_and_chunk_defaults(self):
        with patch.dict("os.environ", {}, clear=True):
            args = build_parser().parse_args(["Interview_audios", "profiles.xlsx"])

        self.assertEqual(args.template, "excels/interview_profiles_template.xlsx")
        self.assertEqual(args.transcript_dir, "audio_transcripts")
        self.assertEqual(args.model, "distil-large-v3")
        self.assertEqual(args.device, "cuda")
        self.assertEqual(args.compute_type, "int8_float16")
        self.assertEqual(args.groq_model, "openai/gpt-oss-20b")
        self.assertEqual(args.chunk_characters, 2000)
        self.assertEqual(args.chunk_overlap, 2)
        self.assertEqual(args.groq_retries, 3)

    def test_groq_environment_model_is_used_and_cli_takes_precedence(self):
        with patch.dict(
            "os.environ",
            {"GROQ_MODEL": "llama-3.3-70b-versatile"},
            clear=True,
        ):
            from_environment = build_parser().parse_args(["audio", "profiles.xlsx"])
            from_cli = build_parser().parse_args(
                [
                    "audio",
                    "profiles.xlsx",
                    "--groq-model",
                    "openai/gpt-oss-120b",
                ]
            )

        self.assertEqual(
            from_environment.groq_model,
            "llama-3.3-70b-versatile",
        )
        self.assertEqual(from_cli.groq_model, "openai/gpt-oss-120b")

    def test_wires_transcriber_extractor_and_chunk_settings_into_pipeline(self):
        calls = []

        def fake_pipeline(**kwargs):
            calls.append(kwargs)
            return (1, 2)

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(
                [
                    "Interview_audios",
                    "excels/interview_profiles.xlsx",
                    "--chunk-characters",
                    "6000",
                    "--chunk-overlap",
                    "1",
                    "--groq-retries",
                    "4",
                ],
                pipeline_runner=fake_pipeline,
                transcriber_factory=FakeTranscriber,
                extractor_factory=FakeExtractor,
                profile_headers_loader=lambda _path: ("Age", "First Name"),
            )

        self.assertEqual(code, 0)
        self.assertEqual(output.getvalue(), "Processed interview ID 1\nProcessed interview ID 2\n")
        self.assertEqual(len(calls), 1)
        call = calls[0]
        self.assertEqual(call["input_path"], "Interview_audios")
        self.assertEqual(call["chunk_characters"], 6000)
        self.assertEqual(call["chunk_overlap"], 1)
        self.assertEqual(call["transcribe"].__self__.model_name, "distil-large-v3")
        self.assertEqual(call["extractor"].profile_headers, ("Age", "First Name"))
        self.assertEqual(call["extractor"].max_retries, 4)

    def test_loads_dotenv_before_resolving_the_groq_model_and_key(self):
        extractors = []

        def load_dotenv():
            os.environ["GROQ_API_KEY"] = "loaded-secret"
            os.environ["GROQ_MODEL"] = "llama-3.3-70b-versatile"

        def extractor_factory(profile_headers, model_name, max_retries):
            extractor = FakeExtractor(profile_headers, model_name, max_retries)
            extractors.append(extractor)
            return extractor

        import os

        with patch.dict("os.environ", {}, clear=True):
            code = main(
                ["audio", "profiles.xlsx"],
                pipeline_runner=lambda **_kwargs: (1,),
                transcriber_factory=FakeTranscriber,
                extractor_factory=extractor_factory,
                profile_headers_loader=lambda _path: ("Age",),
                dotenv_loader=load_dotenv,
            )

        self.assertEqual(code, 0)
        self.assertEqual(extractors[0].model_name, "llama-3.3-70b-versatile")

    def test_missing_groq_api_key_returns_two_without_echoing_a_secret(self):
        errors = io.StringIO()
        with (
            patch.dict("os.environ", {}, clear=True),
            contextlib.redirect_stderr(errors),
        ):
            code = main(
                ["audio", "profiles.xlsx"],
                transcriber_factory=FakeTranscriber,
                profile_headers_loader=lambda _path: ("Age",),
                dotenv_loader=lambda: None,
            )

        self.assertEqual(code, 2)
        self.assertEqual(errors.getvalue(), "error: GROQ_API_KEY is required\n")

    def test_returns_two_for_a_pipeline_error(self):
        def fake_pipeline(**_kwargs):
            raise ValueError("No supported audio files found")

        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = main(
                ["empty", "profiles.xlsx"],
                pipeline_runner=fake_pipeline,
                transcriber_factory=FakeTranscriber,
                extractor_factory=FakeExtractor,
                profile_headers_loader=lambda _path: ("Age",),
            )

        self.assertEqual(code, 2)
        self.assertEqual(errors.getvalue(), "error: No supported audio files found\n")


if __name__ == "__main__":
    unittest.main()

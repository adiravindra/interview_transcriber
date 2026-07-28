import unittest
from pathlib import Path
from unittest.mock import Mock

from transcriber import WhisperTranscriber


class FakeWhisperSegment:
    start = 1.0
    end = 2.5
    text = " Hello. "


class BlankWhisperSegment:
    start = 3.0
    end = 4.0
    text = "   "


class FakeModel:
    def transcribe(self, path, **options):
        self.path = path
        self.options = options
        return iter((FakeWhisperSegment(), BlankWhisperSegment())), {"language": "en"}


class WhisperTranscriberTests(unittest.TestCase):
    def test_uses_gpu_accuracy_defaults(self):
        transcriber = WhisperTranscriber(
            model=FakeModel(),
        )

        self.assertEqual(transcriber.model_name, "distil-large-v3")
        self.assertEqual(transcriber.device, "cuda")
        self.assertEqual(transcriber.compute_type, "int8_float16")

    def test_retains_requested_cuda_compute_type_when_supported(self):
        calls = []

        def factory(model_name, **kwargs):
            calls.append(("factory", model_name, kwargs))
            return FakeModel()

        transcriber = WhisperTranscriber(
            model_factory=factory,
            cuda_runtime_configurer=lambda: calls.append(("runtime",)),
            compute_types_provider=lambda _device: (
                calls.append(("provider",))
                or {"float16", "int8_float16", "int8"}
            ),
        )

        transcriber.transcribe(Path("interview.mp3"))

        self.assertEqual(
            calls,
            [
                ("runtime",),
                ("provider",),
                (
                    "factory",
                    "distil-large-v3",
                    {"device": "cuda", "compute_type": "int8_float16"},
                )
            ],
        )
        self.assertEqual(transcriber.resolved_compute_type, "int8_float16")

    def test_falls_back_to_int8_on_the_same_gpu(self):
        calls = []

        def factory(model_name, **kwargs):
            calls.append((model_name, kwargs))
            return FakeModel()

        transcriber = WhisperTranscriber(
            model_factory=factory,
            cuda_runtime_configurer=lambda: None,
            compute_types_provider=lambda _device: {"int8", "float32"},
        )

        transcriber.transcribe(Path("interview.mp3"))

        self.assertEqual(calls[0][1]["device"], "cuda")
        self.assertEqual(calls[0][1]["compute_type"], "int8")
        self.assertEqual(transcriber.resolved_compute_type, "int8")

    def test_cuda_unavailable_fails_without_constructing_a_cpu_model(self):
        factory = Mock()

        transcriber = WhisperTranscriber(
            model_factory=factory,
            cuda_runtime_configurer=lambda: None,
            compute_types_provider=lambda _device: set(),
        )

        with self.assertRaisesRegex(RuntimeError, "CUDA"):
            transcriber.transcribe(Path("interview.mp3"))

        factory.assert_not_called()

    def test_explicit_cpu_configuration_skips_cuda_detection(self):
        provider = Mock(side_effect=AssertionError("must not be called"))
        calls = []

        def factory(model_name, **kwargs):
            calls.append((model_name, kwargs))
            return FakeModel()

        transcriber = WhisperTranscriber(
            model_name="small.en",
            device="cpu",
            compute_type="int8",
            model_factory=factory,
            cuda_runtime_configurer=lambda: provider(),
            compute_types_provider=provider,
        )

        transcriber.transcribe(Path("interview.mp3"))

        provider.assert_not_called()
        self.assertEqual(
            calls,
            [("small.en", {"device": "cpu", "compute_type": "int8"})],
        )

    def test_converts_model_segments_and_keeps_accuracy_options(self):
        model = FakeModel()
        transcriber = WhisperTranscriber(model=model)

        segments = transcriber.transcribe(Path("interview.mp3"))

        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0].text, "Hello.")
        self.assertEqual((segments[0].start_seconds, segments[0].end_seconds), (1.0, 2.5))
        self.assertEqual(model.path, "interview.mp3")
        self.assertEqual(
            model.options,
            {
                "language": "en",
                "vad_filter": True,
                "beam_size": 5,
                "condition_on_previous_text": False,
            },
        )


if __name__ == "__main__":
    unittest.main()

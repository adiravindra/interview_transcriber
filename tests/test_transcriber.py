import unittest
from pathlib import Path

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
    def test_converts_model_segments_to_application_contract(self):
        model = FakeModel()
        transcriber = WhisperTranscriber(model=model)

        segments = transcriber.transcribe(Path("interview.mp3"))

        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0].text, "Hello.")
        self.assertEqual((segments[0].start_seconds, segments[0].end_seconds), (1.0, 2.5))
        self.assertEqual(model.path, "interview.mp3")
        self.assertEqual(
            model.options,
            {"language": "en", "vad_filter": True, "beam_size": 5},
        )


if __name__ == "__main__":
    unittest.main()

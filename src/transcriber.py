"""Adapt a local faster-whisper model to the application transcript contract."""

from pathlib import Path

from models import TranscriptSegment


class WhisperTranscriber:
    """Lazily load faster-whisper only when the first audio file is processed."""

    def __init__(
        self,
        model_name: str = "small.en",
        device: str = "cpu",
        compute_type: str = "int8",
        model=None,
    ):
        self._model = model
        self._model_name = model_name
        self._device = device
        self._compute_type = compute_type

    def _get_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(
                self._model_name,
                device=self._device,
                compute_type=self._compute_type,
            )
        return self._model

    def transcribe(self, path: Path) -> tuple[TranscriptSegment, ...]:
        """Return nonblank local-model segments in the immutable app format."""
        raw_segments, _ = self._get_model().transcribe(
            str(path),
            language="en",
            vad_filter=True,
            beam_size=5,
        )
        return tuple(
            TranscriptSegment(item.start, item.end, text)
            for item in raw_segments
            if (text := item.text.strip())
        )

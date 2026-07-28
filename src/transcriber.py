"""Adapt a local faster-whisper model to the application transcript contract."""

from pathlib import Path

from cuda_runtime import configure_windows_cuda_runtime
from models import TranscriptSegment


class WhisperTranscriber:
    """Lazily load faster-whisper only when the first audio file is processed."""

    def __init__(
        self,
        model_name: str = "distil-large-v3",
        device: str = "cuda",
        compute_type: str = "int8_float16",
        model=None,
        model_factory=None,
        compute_types_provider=None,
        cuda_runtime_configurer=configure_windows_cuda_runtime,
    ):
        self._model = model
        self._model_name = model_name
        self._device = device
        self._compute_type = compute_type
        self._model_factory = model_factory
        self._compute_types_provider = compute_types_provider
        self._cuda_runtime_configurer = cuda_runtime_configurer
        self._resolved_compute_type = compute_type if model is not None else None

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def device(self) -> str:
        return self._device

    @property
    def compute_type(self) -> str:
        return self._compute_type

    @property
    def resolved_compute_type(self) -> str | None:
        return self._resolved_compute_type

    def _resolve_compute_type(self) -> str:
        if not self._device.casefold().startswith("cuda"):
            return self._compute_type

        try:
            if self._compute_types_provider is None:
                import ctranslate2

                supported = set(ctranslate2.get_supported_compute_types("cuda"))
            else:
                supported = set(self._compute_types_provider("cuda"))
        except Exception as error:
            raise RuntimeError(
                "CUDA was requested but CTranslate2 could not access the GPU"
            ) from error

        if self._compute_type in supported:
            return self._compute_type
        if self._compute_type == "int8_float16" and "int8" in supported:
            return "int8"
        raise RuntimeError(
            "CUDA was requested but no compatible GPU compute type is available"
        )

    def _get_model(self):
        if self._model is None:
            if self._device.casefold().startswith("cuda"):
                self._cuda_runtime_configurer()
            self._resolved_compute_type = self._resolve_compute_type()

            if self._model_factory is None:
                from faster_whisper import WhisperModel

                model_factory = WhisperModel
            else:
                model_factory = self._model_factory

            self._model = model_factory(
                self._model_name,
                device=self._device,
                compute_type=self._resolved_compute_type,
            )
        return self._model

    def transcribe(self, path: Path) -> tuple[TranscriptSegment, ...]:
        """Return nonblank local-model segments in the immutable app format."""
        raw_segments, _ = self._get_model().transcribe(
            str(path),
            language="en",
            vad_filter=True,
            beam_size=5,
            condition_on_previous_text=False,
        )
        return tuple(
            TranscriptSegment(item.start, item.end, text)
            for item in raw_segments
            if (text := item.text.strip())
        )

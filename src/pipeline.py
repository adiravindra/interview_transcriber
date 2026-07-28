"""Coordinate deterministic transcription, mapping, transcript, and workbook output."""

from __future__ import annotations

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from excel_exporter import resolve_interview_id, upsert_interview
from models import InterviewRecord, TranscriptSegment
from qa_pairing import map_answers


SUPPORTED_AUDIO_EXTENSIONS = frozenset({".mp3", ".wav", ".m4a", ".mp4", ".flac"})


def discover_audio_files(input_path: Path) -> tuple[Path, ...]:
    """Return one supported file or a stable case-insensitive directory listing."""
    input_path = Path(input_path)
    if not input_path.exists():
        raise FileNotFoundError(f"Input path does not exist: {input_path}")
    if input_path.is_file():
        if input_path.suffix.lower() not in SUPPORTED_AUDIO_EXTENSIONS:
            raise ValueError(f"Unsupported audio file: {input_path}")
        return (input_path,)
    if not input_path.is_dir():
        raise ValueError(f"Input path is not a file or directory: {input_path}")

    files = tuple(
        path
        for path in input_path.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS
    )
    if not files:
        raise ValueError("No supported audio files found")
    return tuple(sorted(files, key=lambda path: (path.name.casefold(), path.name)))


def format_timestamp(seconds: float) -> str:
    """Format a segment endpoint as minutes, seconds, and milliseconds."""
    total_ms = round(seconds * 1000)
    minutes, remainder = divmod(total_ms, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1_000)
    return f"{minutes:02d}:{whole_seconds:02d}.{milliseconds:03d}"


def render_transcript(segments: tuple[TranscriptSegment, ...]) -> str:
    """Render timestamped transcript segments in their supplied order."""
    return "".join(
        f"[{format_timestamp(item.start_seconds)} - "
        f"{format_timestamp(item.end_seconds)}] {item.text.strip()}\n"
        for item in segments
    )


def _write_transcript_atomically(transcript_path: Path, text: str) -> None:
    """Replace one transcript only after its complete temporary file is written."""
    transcript_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    replaced = False
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            delete=False,
            dir=transcript_path.parent,
            suffix=".tmp",
        ) as temporary:
            temporary.write(text)
            temporary_path = Path(temporary.name)
        os.replace(temporary_path, transcript_path)
        replaced = True
    finally:
        if temporary_path is not None and not replaced and temporary_path.exists():
            temporary_path.unlink()


def run_pipeline(input_path, workbook_path, template_path, transcript_dir, transcribe) -> tuple[int, ...]:
    """Transcribe serial inputs and upsert one stable workbook row per source file."""
    workbook_path = Path(workbook_path)
    template_path = Path(template_path)
    transcript_dir = Path(transcript_dir)
    processed_ids: list[int] = []

    for audio_path in discover_audio_files(Path(input_path)):
        segments = tuple(transcribe(audio_path))
        record = InterviewRecord(audio_path.name, map_answers(segments))
        interview_id = resolve_interview_id(template_path, workbook_path, record.source_audio)
        transcript_path = transcript_dir / f"interview_{interview_id:06d}_transcript.txt"
        _write_transcript_atomically(transcript_path, render_transcript(segments))
        upserted_id = upsert_interview(
            template_path, workbook_path, record, transcript_path
        )
        if upserted_id != interview_id:
            raise RuntimeError(
                f"Resolved interview ID {interview_id} did not match upserted ID {upserted_id}"
            )
        processed_ids.append(interview_id)

    return tuple(processed_ids)

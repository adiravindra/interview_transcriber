"""Coordinate transcription, Groq extraction, audit artifacts, and workbook output."""

from __future__ import annotations

import os
import json
from dataclasses import asdict
from pathlib import Path
from tempfile import NamedTemporaryFile

from excel_exporter import resolve_interview_id, upsert_interview
from models import InterviewRecord, TranscriptSegment
from transcript_chunker import DEFAULT_CHUNK_CHARACTERS, chunk_transcript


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


def _write_text_atomically(output_path: Path, text: str) -> None:
    """Replace a UTF-8 artifact only after its temporary file is complete."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    replaced = False
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            delete=False,
            dir=output_path.parent,
            suffix=".tmp",
        ) as temporary:
            temporary.write(text)
            temporary_path = Path(temporary.name)
        os.replace(temporary_path, output_path)
        replaced = True
    finally:
        if temporary_path is not None and not replaced and temporary_path.exists():
            temporary_path.unlink()


def _write_json_atomically(output_path: Path, payload: dict) -> None:
    _write_text_atomically(
        output_path,
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
    )


def _chunk_audit_payload(source_audio, model_name, chunks, chunk_results) -> dict:
    observation_id = 0
    chunk_payloads: list[dict] = []
    for chunk, observations in zip(chunks, chunk_results, strict=True):
        serialized_observations = []
        for observation in observations:
            observation_id += 1
            serialized_observations.append(
                {"observation_id": observation_id, **asdict(observation)}
            )
        chunk_payloads.append(
            {
                "chunk_index": chunk.index,
                "segment_ids": list(chunk.segment_ids),
                "text": chunk.text,
                "observations": serialized_observations,
            }
        )
    return {
        "source_audio": source_audio,
        "model": model_name,
        "chunks": chunk_payloads,
    }


def _profile_audit_payload(source_audio, model_name, answers) -> dict:
    return {
        "source_audio": source_audio,
        "model": model_name,
        "answers": [asdict(answer) for answer in answers],
    }


def run_pipeline(
    input_path,
    workbook_path,
    template_path,
    transcript_dir,
    transcribe,
    extractor,
    *,
    chunk_characters: int = DEFAULT_CHUNK_CHARACTERS,
    chunk_overlap: int = 2,
) -> tuple[int, ...]:
    """Transcribe, extract, audit, and upsert serial interview inputs."""
    workbook_path = Path(workbook_path)
    template_path = Path(template_path)
    transcript_dir = Path(transcript_dir)
    processed_ids: list[int] = []

    for audio_path in discover_audio_files(Path(input_path)):
        interview_id = resolve_interview_id(
            template_path,
            workbook_path,
            audio_path.name,
        )
        segments = tuple(transcribe(audio_path))
        artifact_stem = transcript_dir / f"interview_{interview_id:06d}"
        transcript_path = artifact_stem.with_name(
            artifact_stem.name + "_transcript.txt"
        )
        chunks_path = artifact_stem.with_name(
            artifact_stem.name + "_extraction_chunks.json"
        )
        profile_path = artifact_stem.with_name(artifact_stem.name + "_profile.json")

        _write_text_atomically(transcript_path, render_transcript(segments))
        chunks = chunk_transcript(
            segments,
            max_characters=chunk_characters,
            overlap_segments=chunk_overlap,
        )
        chunk_results, answers = extractor.extract(chunks)
        _write_json_atomically(
            chunks_path,
            _chunk_audit_payload(
                audio_path.name,
                extractor.model_name,
                chunks,
                chunk_results,
            ),
        )
        _write_json_atomically(
            profile_path,
            _profile_audit_payload(audio_path.name, extractor.model_name, answers),
        )
        record = InterviewRecord(
            audio_path.name,
            extractor.answers_to_mapping(answers),
        )
        upserted_id = upsert_interview(
            template_path, workbook_path, record, transcript_path
        )
        if upserted_id != interview_id:
            raise RuntimeError(
                f"Resolved interview ID {interview_id} did not match upserted ID {upserted_id}"
            )
        processed_ids.append(interview_id)

    return tuple(processed_ids)

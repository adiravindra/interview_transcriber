"""Split timestamped transcripts into bounded, overlapping model inputs."""

from __future__ import annotations

from models import TranscriptChunk, TranscriptSegment


DEFAULT_CHUNK_CHARACTERS = 2000


def _format_timestamp(seconds: float) -> str:
    total_ms = round(seconds * 1000)
    minutes, remainder = divmod(total_ms, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1_000)
    return f"{minutes:02d}:{whole_seconds:02d}.{milliseconds:03d}"


def _render_segment(segment_id: int, segment: TranscriptSegment) -> str:
    return (
        f"S{segment_id:04d} "
        f"[{_format_timestamp(segment.start_seconds)} - "
        f"{_format_timestamp(segment.end_seconds)}] "
        f"{segment.text.strip()}\n"
    )


def chunk_transcript(
    segments: tuple[TranscriptSegment, ...],
    max_characters: int = DEFAULT_CHUNK_CHARACTERS,
    overlap_segments: int = 2,
) -> tuple[TranscriptChunk, ...]:
    """Return complete-segment chunks with stable IDs and bounded overlap."""
    if max_characters <= 0:
        raise ValueError("max_characters must be positive")
    if overlap_segments < 0:
        raise ValueError("overlap_segments must be nonnegative")

    prior_start = float("-inf")
    lines: list[str] = []
    for segment_id, segment in enumerate(segments, start=1):
        if segment.start_seconds < prior_start or segment.end_seconds < segment.start_seconds:
            raise ValueError("Transcript segments must be chronological")
        prior_start = segment.start_seconds
        lines.append(_render_segment(segment_id, segment))

    chunks: list[TranscriptChunk] = []
    start = 0
    while start < len(lines):
        end = start
        character_count = 0
        while end < len(lines):
            next_size = len(lines[end])
            if end > start and character_count + next_size > max_characters:
                break
            character_count += next_size
            end += 1

        segment_ids = tuple(range(start + 1, end + 1))
        chunks.append(
            TranscriptChunk(
                index=len(chunks) + 1,
                segment_ids=segment_ids,
                text="".join(lines[start:end]),
            )
        )
        if end >= len(lines):
            break

        overlap_start = end - min(overlap_segments, end - start)
        start = max(start + 1, overlap_start)

    return tuple(chunks)

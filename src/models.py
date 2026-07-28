"""Immutable data contracts used while parsing interview transcripts."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TranscriptSegment:
    start_seconds: float
    end_seconds: float
    text: str


@dataclass(frozen=True, slots=True)
class QuestionRule:
    key: str
    patterns: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class QuestionOccurrence:
    key: str
    segment_index: int
    start_offset: int
    end_offset: int

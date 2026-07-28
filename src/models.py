"""Immutable data contracts used while parsing interview transcripts."""

from collections.abc import Mapping
from dataclasses import dataclass


CellValue = str | int | float | bool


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


@dataclass(frozen=True, slots=True)
class InterviewRecord:
    source_audio: str
    answers: Mapping[str, CellValue]


@dataclass(frozen=True, slots=True)
class TranscriptChunk:
    index: int
    segment_ids: tuple[int, ...]
    text: str


@dataclass(frozen=True, slots=True)
class ExtractionObservation:
    field: str
    value: CellValue
    evidence: str
    segment_ids: tuple[int, ...]
    confidence: str


@dataclass(frozen=True, slots=True)
class ConsolidatedAnswer:
    field: str
    value: CellValue
    evidence: str
    segment_ids: tuple[int, ...]
    supporting_observation_ids: tuple[int, ...]
    confidence: str

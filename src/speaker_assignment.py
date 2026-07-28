"""Find standardized interviewer prompts in transcript segments."""

import re

from models import QuestionOccurrence, QuestionRule, TranscriptSegment


def _normalise_for_matching(text: str) -> str:
    """Normalise characters without changing any character offsets."""
    return text.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})).replace("\t", " ").replace("\n", " ").replace("\r", " ")


def _starts_at_sentence_boundary(text: str, offset: int) -> bool:
    """Return whether an occurrence starts a segment or a new sentence."""
    preceding_text = text[:offset].rstrip()
    return not preceding_text or preceding_text.endswith((".", "?", "!"))


def find_question_occurrences(
    segments: tuple[TranscriptSegment, ...],
    rules: tuple[QuestionRule, ...],
) -> tuple[QuestionOccurrence, ...]:
    """Return non-overlapping standardized prompt matches in transcript order."""
    occurrences: list[QuestionOccurrence] = []
    compiled = [
        (rule.key, re.compile(pattern, re.IGNORECASE))
        for rule in rules
        for pattern in rule.patterns
    ]
    for segment_index, segment in enumerate(segments):
        candidates: list[QuestionOccurrence] = []
        text = _normalise_for_matching(segment.text)
        for key, pattern in compiled:
            candidates.extend(
                QuestionOccurrence(key, segment_index, match.start(), match.end())
                for match in pattern.finditer(text)
                if _starts_at_sentence_boundary(text, match.start())
            )
        candidates.sort(key=lambda item: (item.start_offset, -(item.end_offset - item.start_offset)))
        accepted: list[QuestionOccurrence] = []
        for candidate in candidates:
            if any(
                candidate.start_offset < item.end_offset
                and item.start_offset < candidate.end_offset
                for item in accepted
            ):
                continue
            accepted.append(candidate)
        occurrences.extend(accepted)
    return tuple(occurrences)

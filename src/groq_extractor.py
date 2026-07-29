"""Extract evidence-backed workbook answers through Groq JSON streams."""

from __future__ import annotations

import json
import math
import os
import time
from collections.abc import Callable, Iterable

from excel_exporter import METADATA_HEADERS
from models import (
    CellValue,
    ConsolidatedAnswer,
    ExtractionObservation,
    TranscriptChunk,
)


CONFIDENCE_VALUES = ("high", "medium", "low")
DEFAULT_MODEL = "openai/gpt-oss-20b"
DEFAULT_MAX_COMPLETION_TOKENS = 2048
MAX_RETRY_DELAY_SECONDS = 60.0


def _create_groq_client(api_key: str):
    from groq import Groq

    return Groq(api_key=api_key)


def _is_supported_value(value) -> bool:
    if not isinstance(value, (str, int, float, bool)):
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, float):
        return math.isfinite(value)
    return True


def _parse_id_list(value, label: str) -> tuple[int, ...]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{label} must be a nonempty array")
    if any(not isinstance(item, int) or isinstance(item, bool) or item <= 0 for item in value):
        raise ValueError(f"{label} must contain positive integers")
    return tuple(value)


def _retry_after_seconds(error: Exception, fallback: float) -> float:
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", None)
    if headers is not None:
        raw_value = headers.get("retry-after")
        try:
            return min(MAX_RETRY_DELAY_SECONDS, max(0.0, float(raw_value)))
        except (TypeError, ValueError):
            pass
    return min(MAX_RETRY_DELAY_SECONDS, max(0.0, fallback))


def _safe_api_error_summary(error: Exception) -> str:
    parts = [type(error).__name__]
    status_code = getattr(error, "status_code", None)
    if status_code is not None:
        parts.append(f"HTTP {status_code}")
    body = getattr(error, "body", None)
    error_body = body.get("error", {}) if isinstance(body, dict) else {}
    code = error_body.get("code") if isinstance(error_body, dict) else None
    if code:
        parts.append(f"code {code}")
    return ", ".join(parts)


def _parse_json_content(content: str):
    content = content.strip()
    if content.startswith("```"):
        lines = content.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        content = "\n".join(lines).strip()
    if not content:
        raise ValueError("Groq returned no final JSON content")
    return json.loads(content)


def _normalized_value(value: CellValue) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return " ".join(str(value).split()).casefold().rstrip(".")


def _segment_source_text(chunk_text: str, segment_ids: tuple[int, ...]) -> str:
    prefixes = tuple(f"S{segment_id:04d} " for segment_id in segment_ids)
    return "\n".join(
        line for line in chunk_text.splitlines() if line.startswith(prefixes)
    )


class GroqInterviewExtractor:
    """Map transcript chunks to validated workbook answers with traceable evidence."""

    def __init__(
        self,
        profile_headers: Iterable[str],
        api_key: str | None = None,
        model_name: str = DEFAULT_MODEL,
        max_retries: int = 3,
        client=None,
        sleeper: Callable[[float], None] = time.sleep,
    ):
        headers = tuple(profile_headers)
        if not headers or any(not isinstance(header, str) or not header for header in headers):
            raise ValueError("profile_headers must contain nonblank strings")
        if len(set(headers)) != len(headers):
            raise ValueError("profile_headers must be unique")
        protected = set(headers).intersection(METADATA_HEADERS)
        if protected:
            raise ValueError(f"Metadata header is not a profile field: {sorted(protected)[0]}")
        if max_retries <= 0:
            raise ValueError("max_retries must be positive")

        resolved_key = api_key or os.environ.get("GROQ_API_KEY")
        if not resolved_key:
            raise ValueError("GROQ_API_KEY is required")

        self.profile_headers = headers
        self.model_name = model_name
        self.max_retries = max_retries
        self._client = client if client is not None else _create_groq_client(resolved_key)
        self._sleeper = sleeper

    @property
    def _uses_gpt_oss_reasoning(self) -> bool:
        return self.model_name.startswith("openai/gpt-oss-")

    def _request_and_validate(
        self,
        *,
        messages: list[dict[str, str]],
        validator: Callable[[object], object],
        salvage_validator: Callable[[object], object] | None = None,
    ):
        last_validation_error: ValueError | None = None
        last_api_summary: str | None = None
        last_payload = None
        attempt_messages = list(messages)
        for attempt in range(self.max_retries):
            raw_content = ""
            try:
                request = {
                    "model": self.model_name,
                    "messages": attempt_messages,
                    "temperature": 1,
                    "max_completion_tokens": DEFAULT_MAX_COMPLETION_TOKENS,
                    "top_p": 1,
                    "stream": True,
                    "stop": None,
                    "response_format": {"type": "json_object"},
                }
                if self._uses_gpt_oss_reasoning:
                    request.update(
                        reasoning_effort="low",
                        include_reasoning=False,
                    )
                stream = self._client.chat.completions.create(
                    **request
                )
                content_parts: list[str] = []
                finish_reason = None
                for event in stream:
                    choice = event.choices[0]
                    content_parts.append(choice.delta.content or "")
                    if choice.finish_reason is not None:
                        finish_reason = choice.finish_reason
                if finish_reason == "length":
                    raise ValueError("Groq completion reached its token limit")
                raw_content = "".join(content_parts)
                payload = _parse_json_content(raw_content)
                last_payload = payload
                return validator(payload)
            except (ValueError, TypeError, KeyError, IndexError, json.JSONDecodeError) as error:
                last_validation_error = (
                    error if isinstance(error, ValueError) else ValueError(str(error))
                )
                last_api_summary = None
                if raw_content.strip():
                    attempt_messages = [
                        *messages,
                        {"role": "assistant", "content": raw_content},
                        {
                            "role": "user",
                            "content": (
                                "Your previous JSON was invalid. Correct it and "
                                "return only the complete JSON object. Use exact "
                                "allowed field names. Keep valid observations, but "
                                "replace invalid question_evidence with an exact "
                                "excerpt from the original transcript chunk. evidence "
                                "may be a concise faithful paraphrase of the answer. "
                                "Correct invalid segment IDs as instructed; "
                                "omit any observation that cannot be corrected. "
                                "Validation error: "
                                f"{last_validation_error}"
                            ),
                        },
                    ]
                retry_delay = min(2**attempt, 8)
            except Exception as error:
                last_validation_error = None
                last_api_summary = _safe_api_error_summary(error)
                retry_delay = _retry_after_seconds(error, min(2**attempt, 8))

            if attempt + 1 < self.max_retries:
                self._sleeper(retry_delay)

        if last_validation_error is not None:
            if salvage_validator is not None and last_payload is not None:
                return salvage_validator(last_payload)
            raise last_validation_error
        detail = f" ({last_api_summary})" if last_api_summary else ""
        raise RuntimeError(
            f"Groq request failed after {self.max_retries} attempts{detail}"
        ) from None

    def _chunk_messages(self, chunk: TranscriptChunk) -> list[dict[str, str]]:
        headers = "\n".join(f"- {header}" for header in self.profile_headers)
        prompt = (
            "Return exactly one valid JSON object whose sole key is observations. "
            "observations is an array. Every observation has exactly seven keys: "
            "field, value, question_evidence, evidence, question_segment_ids, "
            "segment_ids, confidence. field must be one "
            "exact allowed Excel field below. value is a JSON string, number, or "
            "boolean containing the candidate's answer. question_evidence is an "
            "exact nonblank excerpt containing the interviewer question that "
            "clearly requests this field. evidence is an exact nonblank excerpt "
            "or a concise faithful paraphrase of the candidate answer. "
            "question_segment_ids and segment_ids "
            "are arrays of positive "
            "integers without the S prefix. confidence is high, medium, or low. "
            "Use an empty observations array when nothing is supported.\n\n"
            "Extract only when both the corresponding interviewer question and an "
            "explicit candidate answer are present in this chunk. Omit absent or "
            "ambiguous answers; never infer. Do not use interviewer wording as the answer. "
            "Prefer omission or low confidence over guessing.\n\n"
            f"Allowed fields:\n{headers}\n\n"
            f"Extract evidence-backed answers from transcript chunk {chunk.index}.\n\n"
            f"{chunk.text}"
        )
        return [{"role": "user", "content": prompt}]


# add validation for email
    def _validate_observations(
        self,
        payload,
        chunk: TranscriptChunk,
    ) -> tuple[ExtractionObservation, ...]:
        if not isinstance(payload, dict) or set(payload) != {"observations"}:
            raise ValueError("Groq chunk response must contain only observations")
        raw_items = payload["observations"]
        if not isinstance(raw_items, list):
            raise ValueError("observations must be an array")

        expected_keys = {
            "field",
            "value",
            "question_evidence",
            "evidence",
            "question_segment_ids",
            "segment_ids",
            "confidence",
        }
        allowed_segment_ids = set(chunk.segment_ids)
        allowed_segment_ids_text = ", ".join(
            str(segment_id) for segment_id in sorted(allowed_segment_ids)
        )
        observations: list[ExtractionObservation] = []
        for item in raw_items:
            if not isinstance(item, dict) or set(item) != expected_keys:
                raise ValueError("Each observation must match the required schema")
            field = item["field"]
            if field in METADATA_HEADERS or field not in self.profile_headers:
                raise ValueError(f"Unknown workbook field: {field}")
            if not _is_supported_value(item["value"]):
                raise ValueError(f"Unsupported or blank value for field: {field}")
            question_evidence = item["question_evidence"]
            if (
                not isinstance(question_evidence, str)
                or not question_evidence.strip()
            ):
                raise ValueError(
                    f"Nonblank question_evidence is required for field: {field}"
                )
            if question_evidence.strip().casefold() not in chunk.text.casefold():
                raise ValueError(
                    f"question_evidence is not present in the chunk for field: {field}"
                )
            evidence = item["evidence"]
            if not isinstance(evidence, str) or not evidence.strip():
                raise ValueError(f"Nonblank evidence is required for field: {field}")
            question_segment_ids = _parse_id_list(
                item["question_segment_ids"],
                "question_segment_ids",
            )
            if not set(question_segment_ids).issubset(allowed_segment_ids):
                raise ValueError(
                    f"Invalid question_segment_ids for field: {field}; "
                    f"the only allowed segment IDs are: {allowed_segment_ids_text}"
                )
            question_source_text = _segment_source_text(
                chunk.text, question_segment_ids
            )
            if (
                question_evidence.strip().casefold()
                not in question_source_text.casefold()
            ):
                raise ValueError(
                    "question_evidence is not present in the declared "
                    f"question_segment_ids for field: {field}"
                )
            segment_ids = _parse_id_list(item["segment_ids"], "segment_ids")
            if not set(segment_ids).issubset(allowed_segment_ids):
                raise ValueError(
                    f"Invalid segment_ids for field: {field}; "
                    f"the only allowed segment IDs are: {allowed_segment_ids_text}"
                )
            confidence = item["confidence"]
            if confidence not in CONFIDENCE_VALUES:
                raise ValueError(f"Invalid confidence for field: {field}")
            observations.append(
                ExtractionObservation(
                    field=field,
                    value=item["value"],
                    question_evidence=question_evidence.strip(),
                    evidence=evidence.strip(),
                    question_segment_ids=question_segment_ids,
                    segment_ids=segment_ids,
                    confidence=confidence,
                )
            )
        return tuple(observations)

    def _salvage_observations(
        self,
        payload,
        chunk: TranscriptChunk,
    ) -> tuple[ExtractionObservation, ...]:
        """Keep individually valid observations after correction retries fail."""
        if not isinstance(payload, dict) or set(payload) != {"observations"}:
            return ()
        raw_items = payload["observations"]
        if not isinstance(raw_items, list):
            return ()

        observations: list[ExtractionObservation] = []
        for item in raw_items:
            try:
                observations.extend(
                    self._validate_observations({"observations": [item]}, chunk)
                )
            except (ValueError, TypeError, KeyError, IndexError):
                continue
        return tuple(observations)

    def extract_chunk(
        self,
        chunk: TranscriptChunk,
    ) -> tuple[ExtractionObservation, ...]:
        """Extract and locally validate all observations from one chunk."""
        return self._request_and_validate(
            messages=self._chunk_messages(chunk),
            validator=lambda payload: self._validate_observations(payload, chunk),
            salvage_validator=lambda payload: self._salvage_observations(
                payload, chunk
            ),
        )

    def consolidate(
        self,
        observations: tuple[ExtractionObservation, ...],
        valid_segment_ids: set[int],
    ) -> tuple[ConsolidatedAnswer, ...]:
        """Merge equivalent overlap observations and omit genuine conflicts."""
        grouped: dict[str, list[tuple[int, ExtractionObservation]]] = {}
        for observation_id, observation in enumerate(observations, start=1):
            if not (
                set(observation.segment_ids).issubset(valid_segment_ids)
                and set(observation.question_segment_ids).issubset(valid_segment_ids)
            ):
                raise ValueError(
                    f"Invalid consolidated segment for field: {observation.field}"
                )
            grouped.setdefault(observation.field, []).append(
                (observation_id, observation)
            )

        confidence_rank = {"high": 3, "medium": 2, "low": 1}
        answers: list[ConsolidatedAnswer] = []
        for field in self.profile_headers:
            candidates = grouped.get(field, [])
            if not candidates:
                continue
            normalized_values = {
                _normalized_value(observation.value)
                for _observation_id, observation in candidates
            }
            if len(normalized_values) > 1:
                longest = max(normalized_values, key=len)
                if not all(value in longest for value in normalized_values):
                    continue
                candidates = [
                    item
                    for item in candidates
                    if _normalized_value(item[1].value) == longest
                ]

            chosen_id, chosen = max(
                candidates,
                key=lambda item: (
                    confidence_rank[item[1].confidence],
                    len(item[1].segment_ids),
                    len(str(item[1].value)),
                    -item[0],
                ),
            )
            supporting_ids = tuple(item[0] for item in candidates)
            segment_ids = tuple(
                sorted(
                    {
                        segment_id
                        for _observation_id, observation in candidates
                        for segment_id in observation.segment_ids
                    }
                )
            )
            question_segment_ids = tuple(
                sorted(
                    {
                        segment_id
                        for _observation_id, observation in candidates
                        for segment_id in observation.question_segment_ids
                    }
                )
            )
            answers.append(
                ConsolidatedAnswer(
                    field=field,
                    value=chosen.value,
                    question_evidence=chosen.question_evidence,
                    evidence=chosen.evidence,
                    question_segment_ids=question_segment_ids,
                    segment_ids=segment_ids,
                    supporting_observation_ids=supporting_ids,
                    confidence=chosen.confidence,
                )
            )
        return tuple(answers)

    def extract(
        self,
        chunks: tuple[TranscriptChunk, ...],
    ) -> tuple[
        tuple[tuple[ExtractionObservation, ...], ...],
        tuple[ConsolidatedAnswer, ...],
    ]:
        """Extract every chunk, then consolidate the validated observations."""
        chunk_results = tuple(self.extract_chunk(chunk) for chunk in chunks)
        observations = tuple(
            observation
            for chunk_observations in chunk_results
            for observation in chunk_observations
        )
        valid_segment_ids = {
            segment_id for chunk in chunks for segment_id in chunk.segment_ids
        }
        return chunk_results, self.consolidate(observations, valid_segment_ids)

    @staticmethod
    def answers_to_mapping(
        answers: tuple[ConsolidatedAnswer, ...],
    ) -> dict[str, CellValue]:
        """Return exact workbook keys for nonempty consolidated answers."""
        return {answer.field: answer.value for answer in answers}

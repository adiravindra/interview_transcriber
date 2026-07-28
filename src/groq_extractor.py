"""Extract evidence-backed workbook answers through Groq structured outputs."""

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


def _create_groq_client(api_key: str):
    from groq import Groq

    return Groq(api_key=api_key)


def _value_schema() -> dict:
    return {
        "anyOf": (
            {"type": "string"},
            {"type": "number"},
            {"type": "boolean"},
        )
    }


def _observation_item_schema(profile_headers: tuple[str, ...]) -> dict:
    properties = {
        "field": {"type": "string", "enum": list(profile_headers)},
        "value": _value_schema(),
        "evidence": {"type": "string"},
        "segment_ids": {
            "type": "array",
            "items": {"type": "integer"},
        },
        "confidence": {"type": "string", "enum": list(CONFIDENCE_VALUES)},
    }
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _chunk_schema(profile_headers: tuple[str, ...]) -> dict:
    return {
        "type": "object",
        "properties": {
            "observations": {
                "type": "array",
                "items": _observation_item_schema(profile_headers),
            }
        },
        "required": ["observations"],
        "additionalProperties": False,
    }


def _answer_item_schema(profile_headers: tuple[str, ...]) -> dict:
    properties = dict(_observation_item_schema(profile_headers)["properties"])
    properties["supporting_observation_ids"] = {
        "type": "array",
        "items": {"type": "integer"},
    }
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _consolidation_schema(profile_headers: tuple[str, ...]) -> dict:
    return {
        "type": "object",
        "properties": {
            "answers": {
                "type": "array",
                "items": _answer_item_schema(profile_headers),
            }
        },
        "required": ["answers"],
        "additionalProperties": False,
    }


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
            return max(0.0, float(raw_value))
        except (TypeError, ValueError):
            pass
    return fallback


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
    def _uses_strict_schema(self) -> bool:
        return self.model_name.startswith("openai/gpt-oss-")

    def _response_format(self, schema_name: str, schema: dict) -> dict:
        if self._uses_strict_schema:
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": schema_name,
                    "strict": True,
                    "schema": schema,
                },
            }
        return {"type": "json_object"}

    def _request_and_validate(
        self,
        *,
        messages: list[dict[str, str]],
        schema_name: str,
        schema: dict,
        validator: Callable[[object], object],
    ):
        last_validation_error: ValueError | None = None
        for attempt in range(self.max_retries):
            try:
                response = self._client.chat.completions.create(
                    model=self.model_name,
                    messages=messages,
                    temperature=0,
                    response_format=self._response_format(schema_name, schema),
                )
                content = response.choices[0].message.content
                payload = json.loads(content)
                return validator(payload)
            except (ValueError, TypeError, KeyError, IndexError, json.JSONDecodeError) as error:
                last_validation_error = (
                    error if isinstance(error, ValueError) else ValueError(str(error))
                )
                retry_delay = min(2**attempt, 8)
            except Exception as error:
                retry_delay = _retry_after_seconds(error, min(2**attempt, 8))

            if attempt + 1 < self.max_retries:
                self._sleeper(retry_delay)

        if last_validation_error is not None:
            raise last_validation_error
        raise RuntimeError(
            f"Groq request failed after {self.max_retries} attempts"
        ) from None

    def _chunk_messages(self, chunk: TranscriptChunk) -> list[dict[str, str]]:
        headers = "\n".join(f"- {header}" for header in self.profile_headers)
        system = (
            "Return valid JSON only. Extract explicit candidate answers from an "
            "interview transcript chunk. Use only one of the exact allowed Excel "
            "field names below. Omit absent or ambiguous answers; never infer. "
            "Do not use interviewer wording as the answer. Evidence must be an "
            "exact nonblank excerpt from the chunk and segment_ids must identify "
            "the supporting S-numbers. Prefer omission or low confidence over "
            f"guessing.\n\nAllowed fields:\n{headers}"
        )
        user = (
            f"Extract evidence-backed answers from transcript chunk {chunk.index}.\n\n"
            f"{chunk.text}"
        )
        return [{"role": "system", "content": system}, {"role": "user", "content": user}]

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
            "evidence",
            "segment_ids",
            "confidence",
        }
        allowed_segment_ids = set(chunk.segment_ids)
        observations: list[ExtractionObservation] = []
        for item in raw_items:
            if not isinstance(item, dict) or set(item) != expected_keys:
                raise ValueError("Each observation must match the required schema")
            field = item["field"]
            if field in METADATA_HEADERS or field not in self.profile_headers:
                raise ValueError(f"Unknown workbook field: {field}")
            if not _is_supported_value(item["value"]):
                raise ValueError(f"Unsupported or blank value for field: {field}")
            evidence = item["evidence"]
            if not isinstance(evidence, str) or not evidence.strip():
                raise ValueError(f"Nonblank evidence is required for field: {field}")
            if evidence.strip().casefold() not in chunk.text.casefold():
                raise ValueError(f"evidence is not present in the chunk for field: {field}")
            segment_ids = _parse_id_list(item["segment_ids"], "segment_ids")
            if not set(segment_ids).issubset(allowed_segment_ids):
                raise ValueError(f"Invalid segment_ids for field: {field}")
            confidence = item["confidence"]
            if confidence not in CONFIDENCE_VALUES:
                raise ValueError(f"Invalid confidence for field: {field}")
            observations.append(
                ExtractionObservation(
                    field=field,
                    value=item["value"],
                    evidence=evidence.strip(),
                    segment_ids=segment_ids,
                    confidence=confidence,
                )
            )
        return tuple(observations)

    def extract_chunk(
        self,
        chunk: TranscriptChunk,
    ) -> tuple[ExtractionObservation, ...]:
        """Extract and locally validate all observations from one chunk."""
        return self._request_and_validate(
            messages=self._chunk_messages(chunk),
            schema_name="interview_chunk_observations",
            schema=_chunk_schema(self.profile_headers),
            validator=lambda payload: self._validate_observations(payload, chunk),
        )

    @staticmethod
    def _serialize_observations(
        observations: tuple[ExtractionObservation, ...],
    ) -> list[dict]:
        return [
            {
                "observation_id": observation_id,
                "field": item.field,
                "value": item.value,
                "evidence": item.evidence,
                "segment_ids": list(item.segment_ids),
                "confidence": item.confidence,
            }
            for observation_id, item in enumerate(observations, start=1)
        ]

    def _consolidation_messages(
        self,
        observations: tuple[ExtractionObservation, ...],
    ) -> list[dict[str, str]]:
        system = (
            "Return valid JSON only. Consolidate the supplied validated interview "
            "observations into at most one answer per field. Remove overlap "
            "duplicates and combine multi-segment answers when supported. Do not "
            "introduce a field, fact, evidence excerpt, segment ID, or observation "
            "ID absent from the input. Omit ambiguous conflicts rather than guess."
        )
        user = (
            "Consolidate these validated observations:\n"
            + json.dumps(
                self._serialize_observations(observations),
                ensure_ascii=False,
                indent=2,
            )
        )
        return [{"role": "system", "content": system}, {"role": "user", "content": user}]

    def _validate_answers(
        self,
        payload,
        observations: tuple[ExtractionObservation, ...],
        valid_segment_ids: set[int],
    ) -> tuple[ConsolidatedAnswer, ...]:
        if not isinstance(payload, dict) or set(payload) != {"answers"}:
            raise ValueError("Groq consolidation response must contain only answers")
        raw_items = payload["answers"]
        if not isinstance(raw_items, list):
            raise ValueError("answers must be an array")

        expected_keys = {
            "field",
            "value",
            "evidence",
            "segment_ids",
            "supporting_observation_ids",
            "confidence",
        }
        answers: list[ConsolidatedAnswer] = []
        seen_fields: set[str] = set()
        for item in raw_items:
            if not isinstance(item, dict) or set(item) != expected_keys:
                raise ValueError("Each consolidated answer must match the required schema")
            field = item["field"]
            if field in METADATA_HEADERS or field not in self.profile_headers:
                raise ValueError(f"Unknown workbook field: {field}")
            if field in seen_fields:
                raise ValueError(f"Duplicate consolidated field: {field}")
            if not _is_supported_value(item["value"]):
                raise ValueError(f"Unsupported or blank value for field: {field}")
            evidence = item["evidence"]
            if not isinstance(evidence, str) or not evidence.strip():
                raise ValueError(f"Nonblank evidence is required for field: {field}")
            segment_ids = _parse_id_list(item["segment_ids"], "segment_ids")
            if not set(segment_ids).issubset(valid_segment_ids):
                raise ValueError(f"Invalid segment_ids for field: {field}")
            support_ids = _parse_id_list(
                item["supporting_observation_ids"],
                "supporting_observation_ids",
            )
            if not set(support_ids).issubset(range(1, len(observations) + 1)):
                raise ValueError(f"Invalid observation reference for field: {field}")
            supported = tuple(observations[index - 1] for index in support_ids)
            if any(observation.field != field for observation in supported):
                raise ValueError(f"Observation field mismatch for: {field}")
            supported_segments = {
                segment_id
                for observation in supported
                for segment_id in observation.segment_ids
            }
            if not set(segment_ids).issubset(supported_segments):
                raise ValueError(f"Unsupported segment reference for field: {field}")
            if not any(
                evidence.strip().casefold() in observation.evidence.casefold()
                or observation.evidence.casefold() in evidence.strip().casefold()
                for observation in supported
            ):
                raise ValueError(f"Unsupported evidence for field: {field}")
            confidence = item["confidence"]
            if confidence not in CONFIDENCE_VALUES:
                raise ValueError(f"Invalid confidence for field: {field}")

            seen_fields.add(field)
            answers.append(
                ConsolidatedAnswer(
                    field=field,
                    value=item["value"],
                    evidence=evidence.strip(),
                    segment_ids=segment_ids,
                    supporting_observation_ids=support_ids,
                    confidence=confidence,
                )
            )
        return tuple(answers)

    def consolidate(
        self,
        observations: tuple[ExtractionObservation, ...],
        valid_segment_ids: set[int],
    ) -> tuple[ConsolidatedAnswer, ...]:
        """Deduplicate observations into one locally validated answer per field."""
        if not observations:
            return ()
        return self._request_and_validate(
            messages=self._consolidation_messages(observations),
            schema_name="interview_profile_answers",
            schema=_consolidation_schema(self.profile_headers),
            validator=lambda payload: self._validate_answers(
                payload,
                observations,
                valid_segment_ids,
            ),
        )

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

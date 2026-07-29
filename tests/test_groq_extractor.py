import json
import unittest
from unittest.mock import patch

from groq_extractor import (
    MAX_RETRY_DELAY_SECONDS,
    GroqInterviewExtractor,
    _retry_after_seconds,
)
from models import ExtractionObservation, TranscriptChunk


PROFILE_HEADERS = ("Age", "First Name", "Activities/hobbies I enjoy")


class FakeDelta:
    def __init__(self, content):
        self.content = content


class FakeStreamChoice:
    def __init__(self, content, finish_reason=None):
        self.delta = FakeDelta(content)
        self.finish_reason = finish_reason


class FakeStreamChunk:
    def __init__(self, content, finish_reason=None):
        self.choices = (FakeStreamChoice(content, finish_reason),)


class FakeCompletions:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        result = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(result, Exception):
            raise result
        if isinstance(result, tuple) and result and isinstance(result[0], FakeStreamChunk):
            return iter(result)
        content = json.dumps(result)
        midpoint = max(1, len(content) // 2)
        return iter(
            (
                FakeStreamChunk(content[:midpoint]),
                FakeStreamChunk(content[midpoint:], "stop"),
            )
        )


class FakeChat:
    def __init__(self, results):
        self.completions = FakeCompletions(results)


class FakeClient:
    def __init__(self, results):
        self.chat = FakeChat(results)


def observation_payload(**overrides):
    value = {
        "field": "Age",
        "value": 42,
        "question_evidence": "How old are you?",
        "evidence": "I'm 42.",
        "question_segment_ids": [1],
        "segment_ids": [2],
        "confidence": "high",
    }
    value.update(overrides)
    return {"observations": [value]}


def answer_payload(**overrides):
    value = {
        "field": "Age",
        "value": 42,
        "evidence": "I'm 42.",
        "segment_ids": [2],
        "supporting_observation_ids": [1],
        "confidence": "high",
    }
    value.update(overrides)
    return {"answers": [value]}


class GroqInterviewExtractorTests(unittest.TestCase):
    def setUp(self):
        self.chunk = TranscriptChunk(
            index=1,
            segment_ids=(1, 2),
            text=(
                "S0001 [00:00.000 - 00:01.000] How old are you?\n"
                "S0002 [00:01.000 - 00:02.000] I'm 42.\n"
            ),
        )

    def test_requires_api_key_before_constructing_the_sdk_client(self):
        with (
            patch.dict("os.environ", {}, clear=True),
            patch("groq_extractor._create_groq_client") as constructor,
        ):
            with self.assertRaisesRegex(ValueError, "GROQ_API_KEY"):
                GroqInterviewExtractor(PROFILE_HEADERS)

        constructor.assert_not_called()

    def test_caps_excessive_server_retry_intervals_for_cli_runs(self):
        error = RuntimeError("rate limited")
        error.response = type(
            "FakeResponse",
            (),
            {"headers": {"retry-after": "7200"}},
        )()

        delay = _retry_after_seconds(error, fallback=2)

        self.assertEqual(delay, MAX_RETRY_DELAY_SECONDS)

    def test_gpt_oss_uses_working_streaming_json_request_contract(self):
        client = FakeClient((observation_payload(),))
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            client=client,
        )

        observations = extractor.extract_chunk(self.chunk)

        self.assertEqual(observations[0].field, "Age")
        call = client.chat.completions.calls[0]
        self.assertEqual(call["response_format"], {"type": "json_object"})
        self.assertEqual(call["temperature"], 1)
        self.assertEqual(call["max_completion_tokens"], 2048)
        self.assertEqual(call["top_p"], 1)
        self.assertEqual(call["reasoning_effort"], "low")
        self.assertFalse(call["include_reasoning"])
        self.assertTrue(call["stream"])
        self.assertIsNone(call["stop"])
        self.assertEqual(len(call["messages"]), 1)
        self.assertEqual(call["messages"][0]["role"], "user")
        prompt_text = call["messages"][0]["content"]
        self.assertIn("sole key is observations", prompt_text)
        self.assertIn("question_evidence", prompt_text)
        self.assertIn("faithful paraphrase", prompt_text)
        self.assertIn("S0002", prompt_text)
        self.assertIn("Activities/hobbies I enjoy", prompt_text)

    def test_llama_override_omits_gpt_oss_reasoning_parameters(self):
        client = FakeClient((observation_payload(),))
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            model_name="llama-3.3-70b-versatile",
            client=client,
        )

        extractor.extract_chunk(self.chunk)

        call = client.chat.completions.calls[0]
        self.assertEqual(call["response_format"], {"type": "json_object"})
        self.assertNotIn("reasoning_effort", call)
        self.assertNotIn("include_reasoning", call)

    def test_strict_validator_rejects_unknown_blank_and_invalid_observations(self):
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            client=FakeClient((observation_payload(),)),
        )
        invalid_payloads = (
            observation_payload(field="Unknown"),
            observation_payload(field="Interview ID"),
            observation_payload(question_evidence=" "),
            observation_payload(evidence=" "),
            observation_payload(question_segment_ids=[999]),
            observation_payload(segment_ids=[999]),
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    extractor._validate_observations(payload, self.chunk)

    def test_question_excerpt_must_belong_to_its_declared_segment_ids(self):
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            client=FakeClient((observation_payload(),)),
        )
        misplaced_question = observation_payload(question_segment_ids=[2])

        with self.assertRaisesRegex(ValueError, "declared question_segment_ids"):
            extractor._validate_observations(misplaced_question, self.chunk)

    def test_accepts_a_paraphrased_answer_with_valid_source_segment_ids(self):
        client = FakeClient(
            (
                observation_payload(
                    evidence="The candidate says they are forty-two years old."
                ),
            )
        )
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            max_retries=1,
            client=client,
        )

        observations = extractor.extract_chunk(self.chunk)

        self.assertEqual(observations[0].value, 42)
        self.assertEqual(observations[0].segment_ids, (2,))

    def test_consolidates_validated_observations_and_omits_unasked_fields(self):
        client = FakeClient((observation_payload(),))
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            client=client,
        )

        chunk_results, answers = extractor.extract((self.chunk,))

        self.assertEqual(len(chunk_results), 1)
        self.assertEqual(extractor.answers_to_mapping(answers), {"Age": 42})
        self.assertEqual(len(client.chat.completions.calls), 1)

    def test_local_consolidation_merges_duplicates_and_omits_real_conflicts(self):
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            client=FakeClient((observation_payload(),)),
        )
        duplicate_observations = (
            ExtractionObservation(
                "Age", "42", "How old are you?", "I'm 42.", (1,), (2,), "high"
            ),
            ExtractionObservation(
                "Age", 42, "How old are you?", "I'm 42.", (1,), (2,), "high"
            ),
        )
        conflicting_observations = duplicate_observations + (
            ExtractionObservation(
                "Age", 57, "How old are you?", "I am 57.", (1,), (3,), "high"
            ),
        )

        merged = extractor.consolidate(duplicate_observations, {1, 2})
        conflicted = extractor.consolidate(conflicting_observations, {1, 2, 3})

        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0].value, "42")
        self.assertEqual(merged[0].supporting_observation_ids, (1, 2))
        self.assertEqual(conflicted, ())

    def test_retries_transient_invalid_and_truncated_streams(self):
        sleeps = []
        truncated = (
            FakeStreamChunk('{"observations":[', None),
            FakeStreamChunk("", "length"),
        )
        client = FakeClient(
            (
                RuntimeError("temporary failure"),
                truncated,
                observation_payload(),
            )
        )
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="top-secret",
            max_retries=3,
            client=client,
            sleeper=sleeps.append,
        )

        observations = extractor.extract_chunk(self.chunk)

        self.assertEqual(observations[0].value, 42)
        self.assertEqual(len(client.chat.completions.calls), 3)
        self.assertEqual(len(sleeps), 2)
        self.assertNotIn(
            "top-secret",
            repr(client.chat.completions.calls) + repr(observations),
        )

    def test_validation_retry_supplies_the_invalid_json_and_exact_error(self):
        client = FakeClient(
            (
                observation_payload(field="Do you enjoy traveling?"),
                observation_payload(),
            )
        )
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            max_retries=2,
            client=client,
            sleeper=lambda _seconds: None,
        )

        observations = extractor.extract_chunk(self.chunk)

        self.assertEqual(observations[0].field, "Age")
        retry_messages = client.chat.completions.calls[1]["messages"]
        self.assertEqual([message["role"] for message in retry_messages], ["user", "assistant", "user"])
        self.assertIn("Do you enjoy traveling?", retry_messages[1]["content"])
        self.assertIn("Unknown workbook field", retry_messages[2]["content"])
        self.assertIn("exact allowed field names", retry_messages[2]["content"])

    def test_segment_validation_retry_lists_the_only_allowed_chunk_ids(self):
        client = FakeClient(
            (
                observation_payload(segment_ids=[999]),
                observation_payload(),
            )
        )
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            max_retries=2,
            client=client,
            sleeper=lambda _seconds: None,
        )

        observations = extractor.extract_chunk(self.chunk)

        self.assertEqual(observations[0].segment_ids, (2,))
        correction = client.chat.completions.calls[1]["messages"][2]["content"]
        self.assertIn("Invalid segment_ids for field: Age", correction)
        self.assertIn("only allowed segment IDs are: 1, 2", correction)

    def test_after_retries_drops_only_invalid_observations(self):
        valid = observation_payload()["observations"][0]
        invalid = observation_payload(
            field="Activities/hobbies I enjoy",
            value="Hiking",
            segment_ids=[999],
        )["observations"][0]
        mixed_payload = {"observations": [valid, invalid]}
        client = FakeClient((mixed_payload, mixed_payload))
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            max_retries=2,
            client=client,
            sleeper=lambda _seconds: None,
        )

        observations = extractor.extract_chunk(self.chunk)

        self.assertEqual(len(client.chat.completions.calls), 2)
        self.assertEqual(tuple(item.field for item in observations), ("Age",))

if __name__ == "__main__":
    unittest.main()

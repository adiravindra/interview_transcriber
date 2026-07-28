import json
import unittest
from unittest.mock import patch

from groq_extractor import GroqInterviewExtractor
from models import TranscriptChunk


PROFILE_HEADERS = ("Age", "First Name", "Activities/hobbies I enjoy")


class FakeMessage:
    def __init__(self, content):
        self.content = content


class FakeChoice:
    def __init__(self, content):
        self.message = FakeMessage(content)


class FakeResponse:
    def __init__(self, payload):
        self.choices = (FakeChoice(json.dumps(payload)),)


class FakeCompletions:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        result = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(result, Exception):
            raise result
        return FakeResponse(result)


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
        "evidence": "I'm 42.",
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

    def test_gpt_oss_uses_strict_json_schema_and_exact_field_enum(self):
        client = FakeClient((observation_payload(),))
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            client=client,
        )

        observations = extractor.extract_chunk(self.chunk)

        self.assertEqual(observations[0].field, "Age")
        call = client.chat.completions.calls[0]
        response_format = call["response_format"]
        self.assertEqual(response_format["type"], "json_schema")
        self.assertTrue(response_format["json_schema"]["strict"])
        item_schema = response_format["json_schema"]["schema"]["properties"][
            "observations"
        ]["items"]
        self.assertEqual(item_schema["properties"]["field"]["enum"], list(PROFILE_HEADERS))
        prompt_text = "\n".join(message["content"] for message in call["messages"])
        self.assertIn("S0002", prompt_text)
        self.assertIn("Activities/hobbies I enjoy", prompt_text)

    def test_llama_override_uses_json_object_mode(self):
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
        self.assertIn("valid JSON", call["messages"][0]["content"])

    def test_rejects_unknown_metadata_blank_evidence_and_invalid_segments(self):
        invalid_payloads = (
            observation_payload(field="Unknown"),
            observation_payload(field="Interview ID"),
            observation_payload(evidence=" "),
            observation_payload(segment_ids=[999]),
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                client = FakeClient((payload,))
                extractor = GroqInterviewExtractor(
                    PROFILE_HEADERS,
                    api_key="test-key",
                    max_retries=1,
                    client=client,
                )
                with self.assertRaises(ValueError):
                    extractor.extract_chunk(self.chunk)

    def test_rejects_evidence_not_present_in_the_chunk(self):
        client = FakeClient((observation_payload(evidence="I am 57."),))
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            max_retries=1,
            client=client,
        )

        with self.assertRaisesRegex(ValueError, "evidence"):
            extractor.extract_chunk(self.chunk)

    def test_consolidates_validated_observations_and_omits_unasked_fields(self):
        client = FakeClient((observation_payload(), answer_payload()))
        extractor = GroqInterviewExtractor(
            PROFILE_HEADERS,
            api_key="test-key",
            client=client,
        )

        chunk_results, answers = extractor.extract((self.chunk,))

        self.assertEqual(len(chunk_results), 1)
        self.assertEqual(extractor.answers_to_mapping(answers), {"Age": 42})
        consolidation_call = client.chat.completions.calls[1]
        user_content = consolidation_call["messages"][1]["content"]
        self.assertIn('"observation_id": 1', user_content)
        self.assertNotIn('"field": "First Name"', user_content)

    def test_rejects_duplicate_fields_and_unknown_observation_references(self):
        duplicate = answer_payload()["answers"][0]
        invalid_payloads = (
            {"answers": [duplicate, dict(duplicate)]},
            answer_payload(supporting_observation_ids=[2]),
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                client = FakeClient((observation_payload(), payload))
                extractor = GroqInterviewExtractor(
                    PROFILE_HEADERS,
                    api_key="test-key",
                    max_retries=1,
                    client=client,
                )
                observations = extractor.extract_chunk(self.chunk)
                with self.assertRaises(ValueError):
                    extractor.consolidate(observations, {1, 2})

    def test_retries_transient_and_invalid_json_responses(self):
        sleeps = []
        client = FakeClient(
            (
                RuntimeError("temporary failure"),
                {"not_observations": []},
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


if __name__ == "__main__":
    unittest.main()

# Groq Chunk Extraction and GPU Transcription Design

## Status

Approved on 2026-07-28. This design supersedes the regex question/answer
pairing portions of `2026-07-28-interview-transcriber-mvp-design.md`. Workbook
upsert, transcript linking, stable IDs, and blank-unasked-field behavior remain
in force.

### Runtime amendment

Real free-tier verification supersedes any conflicting implementation detail
below:

- use 2,000-character chunks;
- call GPT-OSS with one user message, streamed JSON-object mode,
  `temperature=1`, `top_p=1`, `reasoning_effort=low`,
  `include_reasoning=false`, and a 2,048-token completion cap;
- locally validate the complete streamed JSON;
- require an exact interviewer-question excerpt, allow candidate-answer
  evidence to be faithfully paraphrased, and require valid segment IDs for
  every observation; and
- consolidate overlap duplicates locally, omitting genuine conflicts.

This replaces strict-schema constrained decoding and the second Groq
consolidation call, which were unreliable or exceeded the 8K TPM free-tier
envelope on the supplied transcripts.

## Goal

Improve transcription accuracy and replace the maintained regex prompt catalog
with evidence-backed language-model extraction:

1. transcribe locally on the NVIDIA RTX 3050 GPU;
2. split timestamped transcript segments into bounded overlapping chunks;
3. extract workbook answers from each chunk through Groq as strict JSON;
4. consolidate the chunk observations through Groq as strict JSON;
5. validate the result locally and write only supported answers into Excel; and
6. retain transcript and JSON audit files for every interview.

Questions that were not asked or answers that were not supported by the
transcript remain blank.

## Chosen Services and Models

The application calls Groq directly through the official Python SDK. LangChain
is not used because the MVP needs only chat completions, JSON Schema, retry
handling, and a small deterministic orchestration layer.

The default extraction model is `openai/gpt-oss-20b`. It supports Groq strict
structured outputs and is available within Groq's free-plan rate limits. The
model is configurable through `GROQ_MODEL` and `--groq-model`.
`llama-3.3-70b-versatile` remains an optional override, using JSON-object mode
plus local validation and retry because it does not support strict JSON Schema.

The default local transcription model is `distil-large-v3`, selected for
English long-form accuracy and substantially lower memory and latency than
Whisper Large V3. The default device is `cuda` and the preferred compute type
is `int8_float16`, appropriate for the detected 4 GB RTX 3050. At startup the
adapter checks CTranslate2's supported CUDA compute types and may fall back to
`int8` on the same GPU. It must not silently fall back to CPU. Users can
explicitly request CPU execution with CLI options.

## Configuration and Secrets

`GROQ_API_KEY` is required at runtime and is read only from the environment.
The API key is never accepted as a command-line option, written to logs, saved
in JSON artifacts, or committed.

Defaults:

- Groq model: `openai/gpt-oss-20b`
- Whisper model: `distil-large-v3`
- Whisper device: `cuda`
- Whisper compute type: `int8_float16`
- chunk character budget: `8000`
- chunk overlap: two complete transcript segments
- retry attempts: three

CLI arguments can override non-secret settings. Rate-limit retries honor
Groq's `retry-after` value when present and otherwise use capped exponential
backoff with jitter.

## Data Contracts

Each Whisper result remains a `TranscriptSegment` with start time, end time,
and text. Segments receive stable one-based IDs only while rendering chunks:
`S0001`, `S0002`, and so on.

Each chunk extraction returns:

```json
{
  "observations": [
    {
      "field": "Age",
      "value": 42,
      "evidence": "I'm 42.",
      "segment_ids": [18],
      "confidence": "high"
    }
  ]
}
```

`field` must be one of the exact workbook profile headers from columns D:DO.
`value` may be a string, number, or boolean. Every observation must contain a
nonempty evidence excerpt and at least one segment ID present in the submitted
chunk.

The consolidation response has the same answer information plus
`supporting_observation_ids`. It receives only validated chunk observations,
not an opportunity to invent unrelated data:

```json
{
  "answers": [
    {
      "field": "Age",
      "value": 42,
      "evidence": "I'm 42.",
      "segment_ids": [18],
      "supporting_observation_ids": [3],
      "confidence": "high"
    }
  ]
}
```

There is at most one final answer per workbook field. Fields without supported
answers are omitted rather than filled with empty strings.

## Chunking

Chunking operates on complete timestamped segments rather than splitting raw
characters inside speech. Chunks accumulate segments up to the configured
character budget. Every chunk after the first repeats the final two segments of
the preceding chunk, unless that would prevent forward progress.

The rendered input format is:

```text
S0018 [01:02.100 - 01:05.240] How old are you?
S0019 [01:05.240 - 01:06.800] I'm 42.
```

This keeps timestamps and evidence addressable while avoiding dependence on
regex question detection or speaker-label heuristics.

## Extraction Prompt Policy

The system prompt receives the exact allowed workbook headers and concise
rules:

- extract only explicit candidate answers found in this chunk;
- use the exact target header;
- never infer an answer from demographics, related statements, or general
  knowledge;
- omit a field when the question or answer is absent or ambiguous;
- do not treat interviewer wording as the candidate's answer;
- preserve names, phone numbers, locations, qualifications, and narrative
  meaning;
- include exact supporting segment IDs and a short quoted or paraphrased
  answer summary; and
- prefer low confidence or omission over guessing.

The second-pass prompt deduplicates overlap, joins multi-segment answers,
resolves only evidence-supported conflicts, and emits one value per field. It
may not introduce a field, value, or segment ID that is absent from the
validated observations.

## Local Validation

The application validates both model responses before any workbook mutation:

- top-level shape and required keys;
- exact allowed field names;
- supported scalar value types;
- nonblank values and evidence;
- confidence enum;
- segment IDs belonging to the relevant chunk or transcript;
- observation IDs belonging to the consolidation input;
- no duplicate final fields; and
- no metadata-column writes.

Invalid responses are retried up to the configured limit. Exhausted retries
fail the interview before its workbook row is modified. Validation is required
even when strict structured output is enabled because schema conformance does
not guarantee semantic accuracy.

## Artifacts and Data Flow

For each source audio file:

1. resolve the stable Interview ID;
2. transcribe on the configured local device;
3. atomically save
   `audio_transcripts/interview_XXXXXX_transcript.txt`;
4. construct bounded overlapping chunks;
5. call Groq once per chunk and validate each response;
6. atomically save
   `audio_transcripts/interview_XXXXXX_extraction_chunks.json`;
7. call Groq once to consolidate validated observations;
8. validate and convert the nonempty answers to an `InterviewRecord`;
9. atomically save
   `audio_transcripts/interview_XXXXXX_profile.json`; and
10. upsert the row and transcript link in the cumulative workbook.

The JSON files include model ID, chunk boundaries, observations, and final
answers but never include the API key. Reprocessing the same source overwrites
its three audit artifacts and updates its existing workbook row.

## Module Changes

- Delete `src/qa_pairing.py` and its regex-focused tests.
- Delete `src/speaker_assignment.py`; extraction no longer depends on inferred
  speaker roles.
- Extend `src/models.py` with chunk, observation, and consolidated-answer
  contracts.
- Add `src/transcript_chunker.py` for segment-safe overlapping chunks.
- Add `src/groq_extractor.py` for schemas, prompts, API calls, validation,
  retries, and consolidation.
- Update `src/pipeline.py` to accept an extraction callable and save both JSON
  audit files.
- Update `src/transcriber.py` with GPU-aware defaults and CUDA capability
  checks.
- Update `src/main.py` with Groq and chunk configuration.
- Keep `src/excel_exporter.py` as the validated workbook boundary.

## Failure Behavior

The CLI exits with a concise nonzero error when:

- `GROQ_API_KEY` is absent;
- CUDA is requested but unavailable;
- the Whisper model cannot load or transcribe;
- Groq returns authentication, rate-limit, transport, or exhausted-validation
  errors;
- chunking cannot make forward progress;
- an extraction contains an invalid field, value, or evidence reference; or
- existing workbook/template validation fails.

An interview's workbook row is not changed unless transcription and both
extraction passes complete. All text and JSON outputs use atomic replacement.

## Testing

All automated tests use fake Whisper and Groq clients; tests never download a
model or call the network.

Tests cover:

- GPU defaults and supported-compute selection;
- clear failure when CUDA is unavailable;
- segment-safe chunk boundaries, overlap, and forward progress;
- strict-schema request construction for GPT-OSS;
- JSON-object fallback for Llama;
- response validation and invalid-field rejection;
- transient and rate-limit retries without exposing the API key;
- deterministic consolidation inputs;
- omission of unasked fields;
- atomic transcript and JSON artifact writes;
- workbook upsert and repeat-run behavior; and
- CLI environment/configuration handling.

## End-to-End Verification

After unit tests pass:

1. confirm the RTX 3050 is visible and `distil-large-v3` loads on CUDA;
2. transcribe both supplied recordings;
3. inspect both transcripts for improved accuracy and complete duration;
4. inspect chunk and final JSON for valid evidence references;
5. verify every nonblank workbook cell against the final JSON and transcript;
6. verify unasked fields remain blank;
7. rerun to confirm IDs and row count remain stable;
8. inspect formula errors and links; and
9. render the workbook's horizontal sections and correct destructive clipping
   if necessary.

## Success Criteria

One command processes both supplied recordings using local GPU transcription
and Groq free-tier extraction, produces two complete transcripts and four JSON
audit files, and updates exactly two workbook rows. Every populated profile
cell has traceable transcript evidence, every unasked or unsupported field is
blank, and repeat runs do not duplicate rows.

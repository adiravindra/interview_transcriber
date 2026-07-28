# Groq Chunk Extraction and GPU Transcription Implementation Plan

> **Runtime amendment:** Real Groq free-tier verification changed the extraction
> request to 2,000-character chunks, one-user-message streamed JSON-object mode,
> low hidden reasoning, and a 2,048-token cap. Each observation now requires
> separate question and answer evidence. Consolidation is local and
> conservative; conflicting values are omitted. These decisions supersede
> strict-schema and second-model-pass steps below.

> **Required workflow:** implement test-first, one task at a time, and use the
> verification-before-completion workflow before reporting success.

**Goal:** Replace regex answer pairing with evidence-backed, chunked Groq JSON
extraction and run a more accurate Faster Whisper model on the local NVIDIA
GPU.

**Architecture:** `distil-large-v3` produces timestamped segments on CUDA.
`transcript_chunker.py` creates overlapping segment-safe chunks.
`groq_extractor.py` performs strict-schema chunk extraction and consolidation,
validates evidence references locally, and returns exact workbook-header keys.
The pipeline atomically stores transcript and JSON audit artifacts before
upserting the validated workbook row.

**Tech stack:** Python 3.12, `faster-whisper`, `groq`, `openpyxl`, standard
library `unittest`, and artifact workbook tooling for final inspection.

## Global Constraints

- Use `GROQ_API_KEY` only from the environment.
- Default to `openai/gpt-oss-20b`, `distil-large-v3`, `cuda`, and
  `int8_float16`.
- Never silently fall back from GPU to CPU.
- Never write metadata columns through model output.
- Omit unasked or unsupported fields.
- Never call Groq or download Whisper models in unit tests.
- Preserve the existing template, stable IDs, source deduplication, links, and
  atomic workbook writes.
- Do not commit supplied audio, generated transcripts, JSON audit files, or the
  generated workbook.

---

## Task 1: Add Extraction Data Contracts and Segment-Safe Chunking

**Files:**

- Modify: `src/models.py`
- Create: `src/transcript_chunker.py`
- Create: `tests/test_transcript_chunker.py`

### Step 1: Write failing tests

Cover:

- stable one-based segment IDs;
- no segment split across chunks;
- chunks stay at or below the budget except for one individually oversized
  segment;
- two-segment overlap;
- the final chunk makes forward progress and is not duplicated; and
- rendered lines contain segment ID, start/end timestamps, and text.

### Step 2: Verify RED

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m unittest tests.test_transcript_chunker -v
```

### Step 3: Implement minimal contracts and chunker

Add immutable:

```python
TranscriptChunk(index, segment_ids, text)
ExtractionObservation(field, value, evidence, segment_ids, confidence)
ConsolidatedAnswer(
    field,
    value,
    evidence,
    segment_ids,
    supporting_observation_ids,
    confidence,
)
```

Add:

```python
chunk_transcript(segments, max_characters=8000, overlap_segments=2)
```

Validate positive budget, nonnegative overlap, chronological input, and forward
progress.

### Step 4: Verify GREEN and commit

Run the focused tests, then:

```powershell
git add src/models.py src/transcript_chunker.py tests/test_transcript_chunker.py
git commit -m "feat: chunk timestamped interview transcripts"
```

---

## Task 2: Implement Groq Structured Extraction and Validation

**Files:**

- Create: `src/groq_extractor.py`
- Create: `tests/test_groq_extractor.py`
- Modify: `requirements.txt`

### Step 1: Write failing tests

Use a fake Groq client and cover:

- missing `GROQ_API_KEY` fails before client construction;
- GPT-OSS requests use `response_format.type=json_schema` and `strict=true`;
- Llama override uses JSON-object mode;
- prompts contain exact profile headers and chunk segment IDs;
- valid chunk JSON becomes typed observations;
- unknown headers, metadata headers, blank evidence, invalid segment IDs, and
  unsupported values are rejected;
- final consolidation contains only validated observations;
- duplicate final fields and unknown observation IDs are rejected;
- unasked fields are absent from the returned answer mapping;
- 429/transport failures retry and respect an injected sleeper; and
- API keys never appear in raised errors or serialized audit data.

### Step 2: Verify RED

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m unittest tests.test_groq_extractor -v
```

### Step 3: Implement the extractor

Add:

```python
class GroqInterviewExtractor:
    def __init__(
        self,
        profile_headers,
        api_key=None,
        model_name="openai/gpt-oss-20b",
        max_retries=3,
        client=None,
        sleeper=time.sleep,
    ): ...

    def extract_chunk(self, chunk) -> tuple[ExtractionObservation, ...]: ...
    def consolidate(self, observations, valid_segment_ids)
        -> tuple[ConsolidatedAnswer, ...]: ...
    def extract(self, chunks)
        -> tuple[tuple[ExtractionObservation, ...], tuple[ConsolidatedAnswer, ...]]: ...
```

Build closed JSON Schemas with all item properties required and field names as
an enum. Parse SDK responses through `json.loads`, validate locally, and retry
only transient/API or response-validation failures. Do not retry missing keys
or invalid local configuration.

### Step 4: Add the dependency

Add `groq` to `requirements.txt`.

### Step 5: Verify GREEN and commit

```powershell
git add src/groq_extractor.py tests/test_groq_extractor.py requirements.txt
git commit -m "feat: extract interview answers with Groq JSON"
```

---

## Task 3: Replace Regex Pairing in the Pipeline

**Files:**

- Modify: `src/pipeline.py`
- Modify: `tests/test_pipeline.py`
- Delete: `src/qa_pairing.py`
- Delete: `src/speaker_assignment.py`
- Delete: `tests/test_qa_pairing.py`
- Delete: `tests/test_answer_mapping.py`

### Step 1: Rewrite pipeline tests first

Replace regex-derived synthetic transcript assertions with a fake extractor.
Cover:

- the extractor receives segment-safe chunks and exact workbook profile
  headers;
- transcript, chunk JSON, and final profile JSON are atomically written;
- workbook answers come only from consolidated values;
- missing questions remain blank;
- repeat runs overwrite artifacts and update one row;
- extraction failure does not modify the workbook; and
- failed JSON replacement preserves the prior artifact.

### Step 2: Verify RED

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m unittest tests.test_pipeline -v
```

### Step 3: Implement revised orchestration

Change `run_pipeline` to receive an extractor or extraction factory. For each
audio:

1. resolve the stable ID;
2. transcribe and save the transcript;
3. chunk the segments;
4. extract and consolidate;
5. save chunk JSON and final profile JSON atomically;
6. convert consolidated answers to an `InterviewRecord`; and
7. upsert the workbook row.

Use a generic atomic UTF-8 writer shared by text and JSON. JSON uses
`ensure_ascii=False`, stable indentation, and no secret-bearing request
metadata.

### Step 4: Remove the obsolete regex implementation

Delete the two regex modules and their tests. Confirm `rg "qa_pairing|speaker_assignment"`
returns no production imports or documentation claiming the old architecture
is active.

### Step 5: Verify GREEN and commit

Run pipeline plus exporter tests, then:

```powershell
git add -A src tests
git commit -m "refactor: replace regex pairing with chunk extraction"
```

---

## Task 4: Move Faster Whisper to the Local GPU

**Files:**

- Modify: `src/transcriber.py`
- Modify: `tests/test_transcriber.py`

### Step 1: Write failing tests

Cover:

- defaults are `distil-large-v3`, `cuda`, `int8_float16`;
- requested CUDA compute type is retained when supported;
- `int8` is selected on CUDA when `int8_float16` is unavailable;
- CUDA request fails clearly when no CUDA compute type is available;
- no automatic CPU model construction occurs;
- explicit CPU settings still work; and
- transcription options retain English, VAD, and beam search.

Inject the model factory and supported-compute-type provider so tests remain
hardware-independent.

### Step 2: Verify RED

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m unittest tests.test_transcriber -v
```

### Step 3: Implement GPU-aware loading

Query `ctranslate2.get_supported_compute_types("cuda")` lazily. Prefer
`int8_float16`, then `int8`, and raise an actionable error when CUDA is not
available. Preserve explicit CPU overrides without performing CUDA checks.

### Step 4: Verify GREEN and commit

```powershell
git add src/transcriber.py tests/test_transcriber.py
git commit -m "feat: transcribe interviews on CUDA"
```

---

## Task 5: Add CLI Configuration and Documentation

**Files:**

- Modify: `src/main.py`
- Modify: `tests/test_main.py`
- Modify: `docs/README.md`

### Step 1: Write failing CLI tests

Cover:

- the new GPU/model defaults;
- `GROQ_MODEL` environment override;
- `--groq-model` taking precedence over the environment;
- configurable chunk budget and overlap;
- missing `GROQ_API_KEY` returns exit code 2 without echoing secrets;
- extractor and transcriber are passed into the pipeline; and
- success output includes source name and IDs if the pipeline exposes them.

### Step 2: Verify RED

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m unittest tests.test_main -v
```

### Step 3: Implement CLI wiring

Add:

```text
--groq-model
--chunk-characters
--chunk-overlap
--groq-retries
```

Change existing defaults:

```text
--model distil-large-v3
--device cuda
--compute-type int8_float16
```

Construct the extractor only after workbook profile headers are validated.

### Step 4: Update documentation

Document PowerShell key setup:

```powershell
$env:GROQ_API_KEY = "your-key"
.\.venv\Scripts\python.exe src/main.py Interview_audios excels/interview_profiles.xlsx
```

Explain free-tier rate limiting, GPU requirements, model overrides, generated
JSON files, privacy implications of sending transcript chunks to Groq, and the
explicit CPU fallback command.

### Step 5: Verify GREEN and commit

Run all tests, then:

```powershell
git add src/main.py tests/test_main.py docs/README.md
git commit -m "feat: configure Groq extraction workflow"
```

---

## Task 6: Run the Supplied Interviews on CUDA and Audit Results

**Generated, ignored artifacts:**

- `audio_transcripts/interview_000001_transcript.txt`
- `audio_transcripts/interview_000001_extraction_chunks.json`
- `audio_transcripts/interview_000001_profile.json`
- `audio_transcripts/interview_000002_transcript.txt`
- `audio_transcripts/interview_000002_extraction_chunks.json`
- `audio_transcripts/interview_000002_profile.json`
- `excels/interview_profiles.xlsx`

### Step 1: Install the added SDK

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Step 2: Verify CUDA before the full run

Run `nvidia-smi`, query CTranslate2 supported CUDA compute types, and load
`distil-large-v3` on the GPU. Record actual model/device/compute selection
without printing secrets.

### Step 3: Run the directory workflow

With `GROQ_API_KEY` set in the environment:

```powershell
.\.venv\Scripts\python.exe src/main.py Interview_audios excels/interview_profiles.xlsx
```

Respect free-tier 429 responses through the implemented retry path.

### Step 4: Audit artifacts

For both interviews:

- confirm transcript starts near zero and ends near the audio duration;
- inspect obvious names, numbers, places, qualifications, and relationship
  preferences for transcription quality;
- ensure every final JSON answer references valid observation and segment IDs;
- ensure every evidence excerpt is supported by those segments;
- ensure workbook values equal final JSON values; and
- ensure known unasked fields remain blank.

If a prompt, schema, chunk boundary, or transcription option causes an error,
add a minimal failing regression test before changing production code.

### Step 5: Verify idempotence

Run the command again. The workbook must retain exactly two data rows with IDs
1 and 2 and unique sources.

### Step 6: Commit only source/test/document fixes

Do not add generated artifacts. Commit regression fixes only if needed.

---

## Task 7: Final Structural and Visual Verification

### Step 1: Run fresh automated checks

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q src
git diff --check
git status --short
```

### Step 2: Inspect the workbook

Use artifact workbook tooling to verify:

- exactly one `Interviews` worksheet and 119 unchanged headers;
- exactly two data rows;
- IDs 1 and 2 with unique source names;
- correct relative transcript links;
- workbook values matching final JSON;
- expected blanks; and
- zero formula errors.

### Step 3: Render and inspect all horizontal sections

Render `A1:Q3`, `R1:AZ3`, and `BA1:DO3`. Correct destructive clipping while
preserving the template's schema, styles, widths, and navigation behavior.

### Step 4: Report

Report:

- actual Whisper model/device/compute type;
- actual Groq model;
- fresh test count;
- workbook row/header/link/formula checks; and
- clickable paths to the workbook, two transcripts, and four JSON audit files.

Do not report completion unless all checks succeed.

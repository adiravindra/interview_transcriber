# Interview Transcriber MVP

This command-line tool:

1. transcribes interview audio locally with Faster Whisper;
2. chunks the timestamped transcript without regex question matching;
3. sends the chunks to Groq for evidence-backed JSON extraction; and
4. creates or updates one row in the approved Excel workbook.

Questions that were not asked, ambiguous answers, and unsupported model output
remain blank in Excel.

## Requirements

- Windows with Python 3.12
- an NVIDIA CUDA-capable GPU for the default configuration
- a Groq API key

The current defaults are:

```text
Whisper model:  distil-large-v3
Whisper device: cuda
Compute type:   int8_float16
Groq model:     openai/gpt-oss-20b
```

`distil-large-v3` is a more accurate English long-form model than the previous
`small.en` default while remaining suitable for the repository owner's 4 GB
RTX 3050. If `int8_float16` is unavailable but CUDA INT8 is supported, the
application uses `int8` on the same GPU. It never silently falls back to CPU.

## Install and run

From the repository root in Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:GROQ_API_KEY = "your-groq-api-key"
.\.venv\Scripts\python.exe src/main.py Interview_audios excels/interview_profiles.xlsx
```

The key is read from the environment only. It is not saved in transcripts,
JSON artifacts, the workbook, or logs.

The first run downloads the selected Whisper model. Later runs reuse the local
cache. The input may be one MP3, WAV, M4A, MP4, or FLAC file, or a directory
containing those file types.

## Configuration

```text
--template excels/interview_profiles_template.xlsx
--transcript-dir audio_transcripts
--model distil-large-v3
--device cuda
--compute-type int8_float16
--groq-model openai/gpt-oss-20b
--chunk-characters 2000
--chunk-overlap 2
--groq-retries 3
```

`GROQ_MODEL` can set the model without a CLI argument. A CLI
`--groq-model` value takes precedence. `openai/gpt-oss-20b` is recommended.
The client uses Groq's streamed JSON-object mode with a free-tier-sized
completion limit, then validates the complete object locally.
`llama-3.3-70b-versatile` is also supported with the same JSON and validation
boundary.

To run Whisper explicitly on the CPU:

```powershell
.\.venv\Scripts\python.exe src/main.py Interview_audios excels/interview_profiles.xlsx `
  --model small.en --device cpu --compute-type int8
```

## Outputs

For Interview ID `1`, the pipeline creates:

```text
audio_transcripts/interview_000001_transcript.txt
audio_transcripts/interview_000001_extraction_chunks.json
audio_transcripts/interview_000001_profile.json
```

The chunk JSON records every model observation and its supporting transcript
segment IDs. The profile JSON records the consolidated answers written to the
workbook. The transcript is linked from the corresponding Excel row.

Running the same source filename again overwrites its audit artifacts and
updates its existing workbook row instead of creating a duplicate. Profile
fields omitted on a repeat run are cleared so unasked questions stay blank.

## Free tier and privacy

The default model is available under Groq's free-plan rate limits. The client
retries transient and rate-limit failures, but a large batch can still exhaust
the account's daily quota. Current limits are listed in
[Groq's rate-limit documentation](https://console.groq.com/docs/rate-limits).

Audio transcription remains local, but transcript chunks and extracted
observations are sent to Groq. Do not process interviews through this workflow
unless that data transfer is permitted by the interviewee's consent and your
privacy requirements.

## Limitations

- No advanced speaker diarization or speaker recognition.
- JSON syntax does not guarantee semantic accuracy, so every observation must
  include an exact question excerpt, a quoted or faithfully paraphrased answer,
  valid segment references, and an approved field name.
- Overlap duplicates are consolidated locally. Conflicting values are omitted
  rather than guessed.
- Final output should still be reviewed when used beyond a demo.

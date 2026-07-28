# Interview Transcriber MVP Design

## Purpose

Implement the repository's local command-line MVP and use it to process the
two supplied recordings. Each interview will produce a timestamped plain-text
transcript and one populated row in a cumulative Excel workbook based on the
existing 119-column template.

The pipeline must only record information actually answered in an interview.
If a standardized question is absent, its workbook cell remains blank.

## Scope

The MVP will:

- accept either one supported audio file or a directory of audio files;
- transcribe speech locally with `faster-whisper`;
- retain timestamps in a linked text transcript;
- recognize the standardized interview prompts present in the recordings;
- collect the candidate's complete answer following each recognized prompt;
- map answers to the existing workbook schema without inventing missing data;
- append a new interview row or update the row for an already processed source
  audio file;
- preserve the template's worksheet, headers, formatting, and navigation
  features; and
- process `interview_1.mp3` and `interview_2.mp3` into the delivered workbook.

The MVP will not add a frontend, cloud service, paid API, database, advanced
speaker diarization, or inferred answers for questions that were not asked.

## Approved Approach

Use a schema-aware, deterministic local pipeline. Whisper supplies timestamped
text. A maintained catalog of standardized prompts maps interviewer wording to
one of the template's profile fields. The mapper collects the following
candidate response until the next recognized prompt.

This approach fits the supplied recordings, which are structured intake
interviews, while remaining private, auditable, and testable. It avoids the
cost, privacy implications, and variability of a cloud language-model mapping
step.

## Architecture

The implementation remains a shallow Python application under `src/`:

- `models.py` defines immutable transcript segments and mapped interview
  records.
- `transcriber.py` owns `faster-whisper` model loading and local audio
  transcription.
- `speaker_assignment.py` groups transcript segments into conversational turns
  using recognized prompts and turn boundaries.
- `qa_pairing.py` owns the standardized prompt catalog, field mapping, answer
  collection, and conservative value cleanup.
- `excel_exporter.py` copies or opens the workbook, appends or updates one row,
  preserves formatting, and creates the transcript hyperlink with `openpyxl`.
- `pipeline.py` coordinates transcription, mapping, transcript writing, and
  workbook export.
- `main.py` parses CLI arguments and reports actionable errors.

`openpyxl` is approved for the application's runtime workbook writes because it
is already declared by the repository and keeps the MVP Python-only. Final
workbook inspection and visual verification will use the artifact workbook
tooling.

## Data Flow

1. The CLI receives an audio file or directory and an output workbook path.
2. Supported files are resolved in stable filename order.
3. The template is copied when the requested output workbook does not exist.
4. Whisper produces ordered `TranscriptSegment` values containing start time,
   end time, and text.
5. The prompt matcher identifies interviewer questions and groups the candidate
   response following each question.
6. Recognized answers are written to the exact matching workbook headers.
   Unknown and unasked fields are omitted from the mapped record and therefore
   remain blank.
7. A timestamped transcript is saved under `audio_transcripts/`.
8. The workbook exporter appends or updates the source-audio row and links its
   `Transcript Link` cell to the saved transcript.
9. The workbook is saved atomically to avoid leaving a partially written file.

## IDs, Filenames, and Repeat Runs

Interview IDs are positive integers. New rows receive the next available ID in
the workbook. Inputs processed into an empty workbook in stable filename order
therefore produce:

- `interview_1.mp3` -> Interview ID `1` and
  `audio_transcripts/interview_000001_transcript.txt`;
- `interview_2.mp3` -> Interview ID `2` and
  `audio_transcripts/interview_000002_transcript.txt`.

`Source Audio` is the deduplication key. Reprocessing the same source filename
updates its existing row and transcript instead of appending a duplicate or
changing its Interview ID.

## Prompt Matching and Answer Policy

The prompt catalog will contain explicit aliases for standardized questions,
including short follow-ups such as "Anything to add?" when the preceding field
defines their meaning. Matching will normalize case, punctuation, and minor
Whisper variations without using fuzzy behavior broad enough to misclassify
ordinary candidate statements as questions.

Candidate answers may span multiple transcript segments. Filler and obvious
interviewer acknowledgements are excluded only when they are confidently
recognized. Names, numbers, personal details, and meaning remain faithful to
the audio. The mapper does not derive an answer merely because related
information appears elsewhere.

Ambiguous transcription remains visible in the timestamped transcript. A
workbook field is populated only when both its prompt and corresponding answer
are sufficiently clear.

## Workbook Behavior

The source template is `excels/interview_profiles_template.xlsx`, containing
one worksheet named `Interviews` and 119 headers. The first three columns are:

1. `Interview ID`
2. `Source Audio`
3. `Transcript Link`

The application will validate the complete header sequence before writing.
Existing rows, formulas, styling, column widths, frozen panes, and worksheet
settings must be preserved. New data rows inherit the template's row style.
Transcript links are relative so the workbook and repository remain portable
together.

The delivered cumulative workbook will be written separately from the clean
template at `excels/interview_profiles.xlsx`.

## CLI

The primary commands will be:

```powershell
python src/main.py Interview_audios excels/interview_profiles.xlsx
python src/main.py Interview_audios/interview_1.mp3 excels/interview_profiles.xlsx
```

The directory form processes supported audio files in stable filename order.
Supported formats are MP3, WAV, M4A, MP4, and FLAC.

## Error Handling

The CLI will return a nonzero exit code and a concise message when:

- the input path does not exist;
- a directory contains no supported audio files;
- an audio file is unreadable or transcription fails;
- the template is missing;
- the workbook sheet or 119-column header schema is invalid;
- transcript or workbook output cannot be written; or
- a mapped field is not present in the validated workbook schema.

The exporter will save through a temporary file in the destination directory
and replace the target only after a successful write. A failed run must not
corrupt an existing workbook.

## Testing

Implementation will follow test-driven development.

Unit tests will cover:

- stable input discovery and supported extensions;
- prompt recognition despite case and punctuation differences;
- multi-segment and multi-sentence answers;
- omitted questions producing no mapped value;
- contextual follow-up prompts;
- exclusion of interviewer acknowledgements;
- exact header validation;
- sequential ID allocation;
- updating an existing source row without duplication;
- transcript filename and timestamp formatting;
- relative transcript hyperlinks; and
- CLI error behavior for invalid inputs.

An integration test will feed synthetic transcript segments through mapping,
transcript writing, and workbook export. Routine automated tests will not invoke
Whisper or require network access.

## End-to-End Verification

After automated tests pass, the real recordings will be processed with the
local Whisper model. Verification will include:

- checking both transcript files for timestamps and complete conversations;
- inspecting representative mapped values and every nonblank output cell
  against the audio transcript;
- confirming unasked fields remain blank;
- confirming IDs `1` and `2`, source filenames, and working relative transcript
  links;
- confirming exactly two data rows and no duplicate sources;
- scanning the workbook for formula errors;
- rendering all horizontal sections of the 119-column worksheet; and
- visually checking formatting, legibility, and preservation of the template.

## Success Criteria

The MVP is complete when one CLI command processes the supplied audio directory,
creates the two timestamped transcript files, and produces a verified cumulative
workbook with one accurate row per interview, blank cells for unasked
questions, preserved template formatting, and usable transcript links.

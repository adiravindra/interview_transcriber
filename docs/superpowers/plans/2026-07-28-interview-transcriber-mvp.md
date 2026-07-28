# Interview Transcriber MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and run a local CLI that transcribes the two supplied interview recordings, saves timestamped transcripts, and populates one accurate row per interview in the cumulative Excel workbook.

**Architecture:** Keep the application Python-only. `faster-whisper` produces timestamped segments; a deterministic prompt catalog locates standardized questions even when a Whisper segment contains both speakers; the pairing layer collects text between prompts and conservatively maps it to the existing workbook headers. `openpyxl` appends or updates rows while preserving the approved template, and the final workbook is independently inspected and rendered with the artifact workbook tooling.

**Tech Stack:** Python 3.12, standard-library `unittest`, `faster-whisper`, `openpyxl`, `@oai/artifact-tool` for final workbook inspection/rendering.

## Global Constraints

- Run entirely locally without a frontend, database, paid API, or cloud mapping service.
- Use `excels/interview_profiles_template.xlsx` as the immutable source template.
- Write the cumulative result to `excels/interview_profiles.xlsx`.
- Save transcripts under `audio_transcripts/` using zero-padded Interview IDs.
- Leave a workbook cell blank when its question was not asked.
- Never infer a workbook answer solely from related information elsewhere.
- Use `Source Audio` as the repeat-run deduplication key.
- Preserve existing rows, the 119-column header sequence, formatting, widths, frozen panes, and worksheet settings.
- Implement each behavior test-first and watch its test fail for the expected reason before adding production code.
- Do not add the personal MP3 recordings or generated interview artifacts to Git.

---

## File Structure

### Application files

- `src/models.py`: immutable pipeline data contracts.
- `src/speaker_assignment.py`: question occurrence detection within timestamped segments.
- `src/qa_pairing.py`: prompt catalog, answer collection, contextual follow-ups, and conservative field normalization.
- `src/excel_exporter.py`: workbook validation, ID allocation, row upsert, style copying, hyperlinks, and atomic save.
- `src/transcriber.py`: lazy local Whisper model adapter.
- `src/pipeline.py`: audio discovery, transcript rendering/writing, and end-to-end orchestration.
- `src/main.py`: command-line parser and user-facing exit behavior.

### Test files

- `tests/test_qa_pairing.py`: prompt detection and answer extraction.
- `tests/test_answer_mapping.py`: structured field expansion and conservative normalization.
- `tests/test_excel_exporter.py`: workbook schema and upsert behavior.
- `tests/test_pipeline.py`: discovery, transcript output, and orchestration.
- `tests/test_transcriber.py`: Whisper adapter contract without downloading or running a model.
- `tests/test_main.py`: CLI success/error behavior through dependency injection.

### Documentation and generated artifacts

- Modify `docs/README.md` with installation, CLI, output, and limitations.
- Generate `audio_transcripts/interview_000001_transcript.txt`.
- Generate `audio_transcripts/interview_000002_transcript.txt`.
- Generate `excels/interview_profiles.xlsx`.

---

### Task 1: Detect Questions and Pair Complete Answers

**Files:**

- Modify: `src/models.py`
- Modify: `src/speaker_assignment.py`
- Modify: `src/qa_pairing.py`
- Create: `tests/test_qa_pairing.py`

**Interfaces:**

- Produces:
  - `TranscriptSegment(start_seconds: float, end_seconds: float, text: str)`
  - `QuestionRule(key: str, patterns: tuple[str, ...])`
  - `QuestionOccurrence(key: str, segment_index: int, start_offset: int, end_offset: int)`
  - `find_question_occurrences(segments, rules) -> tuple[QuestionOccurrence, ...]`
  - `pair_raw_answers(segments) -> dict[str, str]`
- Consumes: ordered Whisper segments and the standardized prompt catalog.

- [ ] **Step 1: Write failing pairing tests**

```python
# tests/test_qa_pairing.py
import unittest

from models import TranscriptSegment
from qa_pairing import pair_raw_answers


class PairRawAnswersTests(unittest.TestCase):
    def test_splits_question_and_answer_inside_one_segment(self):
        segments = (
            TranscriptSegment(
                0.0,
                5.0,
                "Let's start with your full name, including any middle name. "
                "Alina Marija Kovac.",
            ),
        )

        self.assertEqual(
            pair_raw_answers(segments)["__full_name__"],
            "Alina Marija Kovac.",
        )

    def test_collects_a_multi_segment_answer_until_the_next_prompt(self):
        segments = (
            TranscriptSegment(0.0, 2.0, "Do you enjoy traveling? Very much."),
            TranscriptSegment(2.0, 4.0, "I've been to Japan and Italy."),
            TranscriptSegment(4.0, 6.0, "Favorite food or restaurant type? Thai."),
        )

        answers = pair_raw_answers(segments)

        self.assertEqual(
            answers["Enjoy travel?"],
            "Very much. I've been to Japan and Italy.",
        )
        self.assertEqual(answers["Favorite type of food/restaurant"], "Thai.")

    def test_keeps_unasked_fields_out_of_the_mapping(self):
        segments = (
            TranscriptSegment(0.0, 2.0, "How old are you? 42."),
        )

        answers = pair_raw_answers(segments)

        self.assertEqual(answers["Age"], "42.")
        self.assertNotIn("Eye colour", answers)

    def test_routes_contextual_follow_up_to_comments_field(self):
        segments = (
            TranscriptSegment(
                0.0,
                8.0,
                "Favorite food or restaurant type? Mediterranean. "
                "Anything to add there? I have a shellfish allergy.",
            ),
        )

        answers = pair_raw_answers(segments)

        self.assertEqual(
            answers["Favorite type of food/restaurant"],
            "Mediterranean.",
        )
        self.assertEqual(
            answers["Favorite food/restaurants - Comments"],
            "I have a shellfish allergy.",
        )

    def test_removes_only_known_trailing_interviewer_acknowledgements(self):
        segments = (
            TranscriptSegment(
                0.0,
                9.0,
                "Do you enjoy traveling? Enormously. That's useful. "
                "Favorite food or restaurant type? Mediterranean.",
            ),
        )

        answers = pair_raw_answers(segments)

        self.assertEqual(answers["Enjoy travel?"], "Enormously.")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the tests and verify RED**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_qa_pairing -v
```

Expected: import or attribute failures because the data contracts and pairing
functions do not exist.

- [ ] **Step 3: Add the immutable data contracts**

```python
# src/models.py
from dataclasses import dataclass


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
```

- [ ] **Step 4: Implement chronological prompt occurrence detection**

In `src/speaker_assignment.py`, normalize curly apostrophes and whitespace but
retain character offsets. Compile prompt aliases with case-insensitive regex,
scan every segment, reject overlapping matches, and sort occurrences by
`(segment_index, start_offset, longest_match_first)`.

```python
def find_question_occurrences(
    segments: tuple[TranscriptSegment, ...],
    rules: tuple[QuestionRule, ...],
) -> tuple[QuestionOccurrence, ...]:
    """Return non-overlapping standardized prompt matches in transcript order."""
```

When two aliases begin at the same character, retain the longest match. A
candidate statement ending with `?` is not a prompt unless it matches a
catalogued alias.

- [ ] **Step 5: Implement the prompt catalog and answer collection**

In `src/qa_pairing.py`, define explicit prompt aliases for every prompt spoken
in the supplied interviews. The catalog must cover these target keys:

```text
__full_name__
Age
__address__
Location City
Email
Res. Phone
Cell phone
Bus. phone (do NOT call)
Call until
Live in
Accommodation - You:
Distance willing to travel
Would you relocate?
Which cities?
Gender
Ethnicity
Cultural/ethnic background
Height
Weight
Dress size
Body type/build
Hair colour
Eye colour
Member's most attractive physical traits
Smoker - Drinker
Interest area
Interest area - Comments
Activities/hobbies I enjoy
Other activities/hobbies
Live sports
Enjoy travel?
Places
Favorite type of food/restaurant
Favorite food/restaurants - Comments
Favorite type of music
Favorite type of music - Comments
Preferred reading material
Preferred reading material - Comments
Most attractive personality traits?
Is there anything else you would like to share about yourself?
Marital status
Since
Length of marriage
Do you have children?
Number of children
Names, ages and employment/education status of children
Custody arrangements
Number of grandchildren and ages
Do you want children/more children?
Do you have pets?
Type of pet
If ''Other'', please specify
Do you have any pet allergies?
Pet allergies - Additional information
Highest education level completed
High school grade
Post secondary years
Degree
Major
Minor
Occupation/job type
Tell me a few words about your occupation
Occupation - Company Name
Income
Faith/Religion
Denomination
Faith/religion - Additional information
Criminal record
How did you hear about Camelot Introductions?
Does partner have to be accepting of HSV?
Preferred gender in partner
Preferred age in partner
Preferred age in partner (- years younger to + years older)
Preferred height in partner
In a partner, the following body type/build is acceptable
Dating people of the same race
Preferred ethnicity in  partner
Preferred physical traits in partner
Preferred personality traits in partner
Activities I want to share with my partner
Preferred activities - Comments
Preferred relationship status
Accept partner with children?
Accept partner with children - Comments
Accept partner with pets?
Accept partner with the following pets
Faith/religion/denomination preferences
Following occupations are acceptable
Following occupation are acceptable - Comments
Are you accepting of a partner with HSV?
MAY be accepting of partner with HSV
What type of relationship are you looking for?
```

Use stateful follow-up rules only for the exact phrases `anything to add`,
`anything to add there`, and `anything you'd add about those`. Route them from
the preceding field to its explicit comments field. Collect text from the end
of one occurrence to the beginning of the next occurrence, including text in
the same segment and later segments.

Strip only an anchored set of interviewer acknowledgements observed in the
recordings, such as `Noted`, `Good to know`, `That's useful`, `That goes in
bold`, and `I'll flag ...`, when they appear at the end of a collected answer.

- [ ] **Step 6: Run the pairing tests and verify GREEN**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_qa_pairing -v
```

Expected: five tests pass with no warnings.

- [ ] **Step 7: Commit the pairing behavior**

```powershell
git add src/models.py src/speaker_assignment.py src/qa_pairing.py tests/test_qa_pairing.py
git commit -m "feat: pair standardized interview answers"
```

---

### Task 2: Expand and Normalize Answers Conservatively

**Files:**

- Modify: `src/qa_pairing.py`
- Create: `tests/test_answer_mapping.py`

**Interfaces:**

- Consumes: raw prompt-key answers from `pair_raw_answers`.
- Produces: `map_answers(segments) -> dict[str, str | int]`, keyed only by
  exact workbook headers.

- [ ] **Step 1: Write failing normalization tests**

```python
# tests/test_answer_mapping.py
import unittest

from models import TranscriptSegment
from qa_pairing import map_answers


class MapAnswersTests(unittest.TestCase):
    def test_splits_full_name_without_inventing_missing_parts(self):
        answers = map_answers(
            (TranscriptSegment(0, 4, "Can you give me your full name? Daniel Robert Fernandez."),)
        )

        self.assertEqual(answers["First Name"], "Daniel")
        self.assertEqual(answers["Middle Name"], "Robert")
        self.assertEqual(answers["Last Name"], "Fernandez")

    def test_expands_city_region_country_from_a_clear_location_answer(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    4,
                    "Which city do you live in? Calgary, Alberta, Canada.",
                ),
            )
        )

        self.assertEqual(answers["Location City"], "Calgary")
        self.assertEqual(answers["Location State/County/Province"], "Alberta")
        self.assertEqual(answers["Location Country"], "Canada")

    def test_expands_a_complete_street_address(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    8,
                    "What's your street address? 1420 Wellington Crescent. "
                    "Is there a unit or apartment number? Unit six. "
                    "Postal code? R3M 0A4.",
                ),
            )
        )

        self.assertEqual(answers["Location Street Address"], "1420 Wellington Crescent")
        self.assertEqual(answers["Location Suite/Apt #"], "Unit 6")
        self.assertEqual(answers["Location Postal/Zip code"], "R3M 0A4")

    def test_records_maybe_hsv_separately_from_yes(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    6,
                    "Would you be open to a partner who does? "
                    "I'd want to talk to a doctor first, so maybe.",
                ),
            )
        )

        self.assertEqual(
            answers["MAY be accepting of partner with HSV"],
            "Maybe - wants medical advice first",
        )
        self.assertNotIn("Are you accepting of a partner with HSV?", answers)

    def test_does_not_create_a_business_phone_without_a_number(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    6,
                    "Do you have a work number? I do, but please don't call it.",
                ),
            )
        )

        self.assertNotIn("Bus. phone (do NOT call)", answers)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the tests and verify RED**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_answer_mapping -v
```

Expected: failure because `map_answers` is missing.

- [ ] **Step 3: Implement explicit structured expansions**

Add small, independent helpers in `src/qa_pairing.py`:

```python
def split_full_name(value: str) -> dict[str, str]:
    """Map two or three clear name tokens; otherwise keep the whole value as First Name."""


def split_location(value: str) -> dict[str, str]:
    """Split exactly three comma-separated city/region/country parts."""


def normalize_phone(value: str) -> str | None:
    """Return a formatted phone only when at least ten digits are present."""


def map_answers(
    segments: tuple[TranscriptSegment, ...],
) -> dict[str, str | int]:
    """Return conservative values keyed by validated workbook headers."""
```

Implement explicit expansions for:

- full name -> first, middle, last;
- clear `city, region, country` -> three location columns;
- street, unit, and postal prompts -> their exact address columns;
- age -> integer;
- distance answer -> raw `Distance willing to travel` plus numeric
  `Number of km?` only when a kilometer count is spoken;
- preferred age answer -> raw preferred range plus the spoken younger/older
  description;
- education answer -> degree, major, and minor only when each phrase is
  present;
- HSV answer -> `Are you accepting...` for a clear yes, `MAY be accepting...`
  for a conditional/maybe response, or neither for an unasked prompt; and
- phone values -> normalized phone string only when a number is present.

Remove terminal punctuation from short scalar cells, but keep punctuation and
sentence boundaries in narrative answers. Do not translate free text into
categorical values that the candidate did not say.

- [ ] **Step 4: Run all mapping tests and verify GREEN**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_qa_pairing tests.test_answer_mapping -v
```

Expected: ten tests pass.

- [ ] **Step 5: Commit normalization behavior**

```powershell
git add src/qa_pairing.py tests/test_answer_mapping.py
git commit -m "feat: normalize mapped interview fields"
```

---

### Task 3: Upsert Interview Rows in the Workbook

**Files:**

- Modify: `src/models.py`
- Modify: `src/excel_exporter.py`
- Create: `tests/test_excel_exporter.py`

**Interfaces:**

- Produces:
  - `InterviewRecord(source_audio: str, answers: Mapping[str, CellValue])`
  - `validate_headers(headers, expected_headers) -> None`
  - `resolve_interview_id(template_path, workbook_path, source_audio) -> int`
  - `upsert_interview(template_path, workbook_path, record, transcript_path) -> int`
- Consumes: the approved template, mapped answers, and transcript path.

- [ ] **Step 1: Write failing workbook tests**

```python
# tests/test_excel_exporter.py
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from excel_exporter import upsert_interview
from models import InterviewRecord


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "excels" / "interview_profiles_template.xlsx"


class ExcelExporterTests(unittest.TestCase):
    def test_appends_then_updates_the_same_source_without_duplication(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "profiles.xlsx"
            transcript = Path(folder) / "audio_transcripts" / "interview_000001_transcript.txt"
            transcript.parent.mkdir()
            transcript.write_text("transcript", encoding="utf-8")

            first_id = upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview_1.mp3", {"First Name": "Daniel"}),
                transcript,
            )
            second_id = upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview_1.mp3", {"First Name": "Dan"}),
                transcript,
            )

            workbook = load_workbook(output)
            sheet = workbook["Interviews"]
            self.assertEqual((first_id, second_id), (1, 1))
            self.assertEqual(sheet.max_row, 2)
            self.assertEqual(sheet["L2"].value, "Dan")
            self.assertEqual(sheet["B2"].value, "interview_1.mp3")

    def test_allocates_sequential_ids_and_relative_transcript_links(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "excels" / "profiles.xlsx"
            first_transcript = root / "audio_transcripts" / "interview_000001_transcript.txt"
            second_transcript = root / "audio_transcripts" / "interview_000002_transcript.txt"
            first_transcript.parent.mkdir()
            first_transcript.write_text("one", encoding="utf-8")
            second_transcript.write_text("two", encoding="utf-8")

            first_id = upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview_1.mp3", {}),
                first_transcript,
            )
            second_id = upsert_interview(
                TEMPLATE,
                output,
                InterviewRecord("interview_2.mp3", {}),
                second_transcript,
            )

            workbook = load_workbook(output)
            sheet = workbook["Interviews"]
            self.assertEqual((first_id, second_id), (1, 2))
            self.assertEqual(
                sheet["C3"].hyperlink.target,
                "../audio_transcripts/interview_000002_transcript.txt",
            )

    def test_rejects_an_unknown_answer_header(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "Unknown workbook field"):
                upsert_interview(
                    TEMPLATE,
                    Path(folder) / "profiles.xlsx",
                    InterviewRecord("interview.mp3", {"Made Up Field": "value"}),
                    Path(folder) / "transcript.txt",
                )


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the exporter tests and verify RED**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_excel_exporter -v
```

Expected: import or attribute failures because the exporter behavior is absent.

- [ ] **Step 3: Add the record contract**

```python
# src/models.py
from collections.abc import Mapping
from dataclasses import dataclass

CellValue = str | int | float | bool


@dataclass(frozen=True, slots=True)
class InterviewRecord:
    source_audio: str
    answers: Mapping[str, CellValue]
```

- [ ] **Step 4: Implement validation, style copying, upsert, and atomic save**

In `src/excel_exporter.py`:

```python
TEMPLATE_SHEET = "Interviews"
METADATA_HEADERS = ("Interview ID", "Source Audio", "Transcript Link")


def validate_headers(
    headers: tuple[str, ...],
    expected_headers: tuple[str, ...],
) -> None:
    if (
        len(headers) != 119
        or headers[:3] != METADATA_HEADERS
        or headers != expected_headers
    ):
        raise ValueError("Workbook schema must contain the approved 119 headers.")


def resolve_interview_id(
    template_path: Path,
    workbook_path: Path,
    source_audio: str,
) -> int:
    """Return the existing source ID or the next available positive ID."""


def upsert_interview(
    template_path: Path,
    workbook_path: Path,
    record: InterviewRecord,
    transcript_path: Path,
) -> int:
    """Append or replace one source-audio row and atomically save the workbook."""
```

Behavior:

1. Open `workbook_path` if present; otherwise load `template_path`.
2. Load the approved headers from the template and require the output workbook
   to contain exactly one `Interviews` worksheet with that exact sequence.
3. Reject any answer key absent from the headers before mutating cells.
4. Find an existing row by exact `Source Audio`; otherwise allocate
   `max(existing positive Interview ID) + 1`.
5. For an update, clear only profile values in columns D:DO before writing the
   new answer mapping so fields omitted on the new run become blank.
6. Copy row-2 style, number format, alignment, protection, and border to every
   cell in a newly appended row.
7. Write the metadata cells, set `Transcript Link` display text to `Open
   transcript`, and use a forward-slash relative hyperlink from the workbook
   directory.
8. Save to a `NamedTemporaryFile(delete=False, dir=workbook_path.parent,
   suffix=".xlsx")`, close it, and use `os.replace` only after `workbook.save`
   succeeds.
9. Delete the temporary file in a `finally` block if replacement did not
   happen.

- [ ] **Step 5: Run the exporter tests and verify GREEN**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_excel_exporter -v
```

Expected: three tests pass and temporary directories contain no orphaned
workbook files.

- [ ] **Step 6: Commit workbook export behavior**

```powershell
git add src/models.py src/excel_exporter.py tests/test_excel_exporter.py
git commit -m "feat: upsert interview workbook rows"
```

---

### Task 4: Orchestrate Files, Transcripts, and Mapped Records

**Files:**

- Modify: `src/pipeline.py`
- Create: `tests/test_pipeline.py`

**Interfaces:**

- Produces:
  - `discover_audio_files(input_path: Path) -> tuple[Path, ...]`
  - `format_timestamp(seconds: float) -> str`
  - `render_transcript(segments) -> str`
  - `run_pipeline(input_path, workbook_path, template_path, transcript_dir, transcribe) -> tuple[int, ...]`
- Consumes: a transcription callable returning ordered segments.

- [ ] **Step 1: Write failing pipeline tests**

```python
# tests/test_pipeline.py
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from models import TranscriptSegment
from pipeline import discover_audio_files, render_transcript, run_pipeline


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "excels" / "interview_profiles_template.xlsx"


class PipelineTests(unittest.TestCase):
    def test_discovers_supported_audio_in_stable_case_insensitive_order(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("b.MP3", "A.wav", "notes.txt"):
                (root / name).touch()

            self.assertEqual(
                tuple(path.name for path in discover_audio_files(root)),
                ("A.wav", "b.MP3"),
            )

    def test_renders_timestamped_transcript(self):
        text = render_transcript(
            (
                TranscriptSegment(0.0, 1.25, "Good morning."),
                TranscriptSegment(61.5, 64.0, "How old are you? 42."),
            )
        )

        self.assertEqual(
            text,
            "[00:00.000 - 00:01.250] Good morning.\n"
            "[01:01.500 - 01:04.000] How old are you? 42.\n",
        )

    def test_runs_two_inputs_and_creates_rows_and_transcripts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            audio_dir = root / "audio"
            audio_dir.mkdir()
            (audio_dir / "interview_2.mp3").touch()
            (audio_dir / "interview_1.mp3").touch()
            workbook_path = root / "excels" / "profiles.xlsx"
            transcript_dir = root / "audio_transcripts"

            def fake_transcribe(path):
                age = "42" if path.name == "interview_1.mp3" else "51"
                return (
                    TranscriptSegment(0.0, 2.0, f"How old are you? {age}."),
                )

            ids = run_pipeline(
                audio_dir,
                workbook_path,
                TEMPLATE,
                transcript_dir,
                fake_transcribe,
            )

            self.assertEqual(ids, (1, 2))
            self.assertTrue(
                (transcript_dir / "interview_000001_transcript.txt").exists()
            )
            workbook = load_workbook(workbook_path)
            sheet = workbook["Interviews"]
            self.assertEqual(sheet["B2"].value, "interview_1.mp3")
            self.assertEqual(sheet["B3"].value, "interview_2.mp3")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the pipeline tests and verify RED**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_pipeline -v
```

Expected: failure because pipeline functions are absent.

- [ ] **Step 3: Implement deterministic discovery and transcript rendering**

```python
SUPPORTED_AUDIO_EXTENSIONS = frozenset({".mp3", ".wav", ".m4a", ".mp4", ".flac"})


def discover_audio_files(input_path: Path) -> tuple[Path, ...]:
    """Return one file or a stable case-insensitive directory listing."""


def format_timestamp(seconds: float) -> str:
    total_ms = round(seconds * 1000)
    minutes, remainder = divmod(total_ms, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1_000)
    return f"{minutes:02d}:{whole_seconds:02d}.{milliseconds:03d}"


def render_transcript(segments: tuple[TranscriptSegment, ...]) -> str:
    return "".join(
        f"[{format_timestamp(item.start_seconds)} - "
        f"{format_timestamp(item.end_seconds)}] {item.text.strip()}\n"
        for item in segments
    )
```

Raise `FileNotFoundError` for a missing input, `ValueError` for an unsupported
single file, and `ValueError("No supported audio files found")` for an empty
directory.

- [ ] **Step 4: Implement orchestration with transcript-safe ID assignment**

`run_pipeline` must process files serially. For each file:

1. Transcribe and map before writing outputs.
2. Call `resolve_interview_id` for the row's existing or newly allocated ID.
3. Build the final transcript filename from that ID.
4. Write the transcript atomically using a temporary file in
   `transcript_dir` followed by `os.replace`.
5. Call `upsert_interview` with the final transcript path. Assert that its
   returned ID equals the ID resolved in step 2; a mismatch raises
   `RuntimeError` and prevents reporting the source as processed.

Keep the public result `tuple[int, ...]` in input order. Because the MVP is a
single-process CLI, no concurrent writer can allocate an ID between resolution
and upsert.

- [ ] **Step 5: Run pipeline and prior tests and verify GREEN**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_pipeline tests.test_excel_exporter tests.test_qa_pairing tests.test_answer_mapping -v
```

Expected: all tests pass.

- [ ] **Step 6: Commit orchestration behavior**

```powershell
git add src/pipeline.py src/excel_exporter.py tests/test_pipeline.py tests/test_excel_exporter.py
git commit -m "feat: orchestrate interview processing"
```

---

### Task 5: Add the Local Whisper Adapter and CLI

**Files:**

- Modify: `src/transcriber.py`
- Modify: `src/main.py`
- Create: `tests/test_transcriber.py`
- Create: `tests/test_main.py`
- Modify: `docs/README.md`

**Interfaces:**

- Produces:
  - `WhisperTranscriber(model_name, device, compute_type)`
  - `WhisperTranscriber.transcribe(path) -> tuple[TranscriptSegment, ...]`
  - `build_parser() -> argparse.ArgumentParser`
  - `main(argv=None, pipeline_runner=run_pipeline) -> int`
- Consumes: the pipeline and the installed local `faster-whisper` runtime.

- [ ] **Step 1: Write failing adapter and CLI tests**

```python
# tests/test_transcriber.py
import unittest
from pathlib import Path

from transcriber import WhisperTranscriber


class FakeWhisperSegment:
    start = 1.0
    end = 2.5
    text = " Hello. "


class FakeModel:
    def transcribe(self, path, **options):
        return iter((FakeWhisperSegment(),)), {"language": "en"}


class WhisperTranscriberTests(unittest.TestCase):
    def test_converts_model_segments_to_application_contract(self):
        transcriber = WhisperTranscriber(model=FakeModel())

        segments = transcriber.transcribe(Path("interview.mp3"))

        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0].text, "Hello.")
        self.assertEqual((segments[0].start_seconds, segments[0].end_seconds), (1.0, 2.5))


if __name__ == "__main__":
    unittest.main()
```

```python
# tests/test_main.py
import unittest

from main import main


class MainTests(unittest.TestCase):
    def test_returns_zero_after_pipeline_success(self):
        calls = []

        def fake_pipeline(**kwargs):
            calls.append(kwargs)
            return (1, 2)

        code = main(
            ["Interview_audios", "excels/interview_profiles.xlsx"],
            pipeline_runner=fake_pipeline,
        )

        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1)

    def test_returns_two_for_a_user_input_error(self):
        def fake_pipeline(**kwargs):
            raise ValueError("No supported audio files found")

        code = main(
            ["empty", "profiles.xlsx"],
            pipeline_runner=fake_pipeline,
        )

        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run adapter and CLI tests and verify RED**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_transcriber tests.test_main -v
```

Expected: failures because adapter and CLI behavior are absent.

- [ ] **Step 3: Implement lazy Whisper loading**

```python
class WhisperTranscriber:
    def __init__(
        self,
        model_name: str = "small.en",
        device: str = "cpu",
        compute_type: str = "int8",
        model=None,
    ):
        self._model = model
        self._model_name = model_name
        self._device = device
        self._compute_type = compute_type

    def _get_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            self._model = WhisperModel(
                self._model_name,
                device=self._device,
                compute_type=self._compute_type,
            )
        return self._model

    def transcribe(self, path: Path) -> tuple[TranscriptSegment, ...]:
        raw_segments, _ = self._get_model().transcribe(
            str(path),
            language="en",
            vad_filter=True,
            beam_size=5,
        )
        return tuple(
            TranscriptSegment(item.start, item.end, item.text.strip())
            for item in raw_segments
            if item.text.strip()
        )
```

- [ ] **Step 4: Implement the CLI**

The parser accepts positional `input` and `workbook`, plus:

```text
--template excels/interview_profiles_template.xlsx
--transcript-dir audio_transcripts
--model small.en
--device cpu
--compute-type int8
```

`main` creates `WhisperTranscriber`, calls `run_pipeline`, prints each processed
ID, and returns `0`. Catch `FileNotFoundError`, `ValueError`, `OSError`, and
Whisper runtime errors at the CLI boundary, write `error: <message>` to stderr,
and return `2`. Do not catch `KeyboardInterrupt`.

- [ ] **Step 5: Update the README**

Replace the skeleton status with the implemented workflow. Document:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src/main.py Interview_audios excels/interview_profiles.xlsx
```

Explain the first-run model download, local processing, output paths, repeat-run
upsert behavior, blank unasked fields, and the absence of advanced diarization.

- [ ] **Step 6: Run adapter, CLI, and full tests and verify GREEN**

Run:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Expected: all tests pass with no model download.

- [ ] **Step 7: Commit the runnable MVP**

```powershell
git add src/transcriber.py src/main.py tests/test_transcriber.py tests/test_main.py docs/README.md
git commit -m "feat: add local transcription cli"
```

---

### Task 6: Process the Real Interviews and Close Mapping Gaps

**Files:**

- Generate, do not commit: `audio_transcripts/interview_000001_transcript.txt`
- Generate, do not commit: `audio_transcripts/interview_000002_transcript.txt`
- Generate, do not commit: `excels/interview_profiles.xlsx`
- Modify as failures require: `src/qa_pairing.py`
- Modify as failures require: `tests/test_qa_pairing.py`
- Modify as failures require: `tests/test_answer_mapping.py`

**Interfaces:**

- Consumes: `Interview_audios/interview_1.mp3`,
  `Interview_audios/interview_2.mp3`, and the clean workbook template.
- Produces: two transcripts and one cumulative workbook.

- [ ] **Step 1: Run the real directory workflow**

```powershell
.\.venv\Scripts\python.exe src/main.py Interview_audios excels/interview_profiles.xlsx
```

Expected:

```text
Processed interview ID 1: interview_1.mp3
Processed interview ID 2: interview_2.mp3
```

- [ ] **Step 2: Inspect transcript completeness**

Confirm both files begin near `00:00.000`, end near their measured durations
(approximately 6:58 and 10:02), contain chronological timestamps, and include
the closing conversation.

Use:

```powershell
Get-Content audio_transcripts\interview_000001_transcript.txt -First 5
Get-Content audio_transcripts\interview_000001_transcript.txt -Tail 5
Get-Content audio_transcripts\interview_000002_transcript.txt -First 5
Get-Content audio_transcripts\interview_000002_transcript.txt -Tail 5
```

- [ ] **Step 3: Audit every populated cell against its transcript**

Use the 119 workbook headers as the audit keys. For rows 2 and 3:

1. List every nonblank profile cell from columns D:DO.
2. Locate its supporting answer in the corresponding timestamped transcript.
3. Confirm the prompt was actually asked.
4. Confirm the value contains the whole answer without interviewer text.
5. Confirm materially unasked fields are blank.

At minimum, verify these known differentiators:

```text
Interview 1:
First Name = Daniel
Age = 42
Location City = Calgary
Gender = Male
Do you have children? = Yes
Number of children = 2
Degree = Bachelor of Science
Occupation/job type = Software engineer
Preferred gender in partner = Female
MAY be accepting of partner with HSV = Maybe - wants medical advice first
Number of grandchildren and ages = blank
Dress size = blank

Interview 2:
First Name = Alina
Age = 51
Location City = Winnipeg
Gender = Female
Dress size = 12
Marital status = Widowed
Number of grandchildren and ages = Two: boy age 4; girl nearly 2
Degree = Master of Fine Arts
Occupation/job type = Ceramics instructor and artist
Preferred gender in partner = Male
Are you accepting of a partner with HSV? = Yes
Email = blank
Custody arrangements = blank
```

- [ ] **Step 4: Fix each real mapping gap test-first**

For every missed or contaminated answer:

1. Copy the smallest relevant transcript excerpt into the appropriate unit
   test as a literal `TranscriptSegment`.
2. Run that individual test and confirm it fails for the observed mapping gap.
3. Add or narrow one prompt alias, contextual rule, or acknowledgement rule.
4. Run the individual test and confirm it passes.
5. Run the entire unit suite.
6. Re-run the real directory workflow, which must update IDs 1 and 2 rather
   than append rows 4 and 5.

- [ ] **Step 5: Verify idempotence**

Run the real CLI a second time and inspect the workbook. It must still contain
one header row plus exactly two data rows, with IDs 1 and 2 and unique `Source
Audio` values.

- [ ] **Step 6: Commit only source and regression tests**

```powershell
git add src/qa_pairing.py tests/test_qa_pairing.py tests/test_answer_mapping.py
git commit -m "fix: cover supplied interview prompts"
```

If the first real run exposed no mapping gaps, skip this commit instead of
creating an empty commit.

---

### Task 7: Verify the Workbook Structurally and Visually

**Files:**

- Verify: `excels/interview_profiles.xlsx`
- Verify: both generated transcript files.

**Interfaces:**

- Consumes: final generated artifacts and the complete implementation.
- Produces: fresh evidence for test, workbook, and visual completion claims.

- [ ] **Step 1: Run the complete automated test suite**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Expected: zero failures and zero errors.

- [ ] **Step 2: Compile all application modules**

```powershell
.\.venv\Scripts\python.exe -m compileall -q src
```

Expected: exit code `0`.

- [ ] **Step 3: Inspect workbook values and links with artifact tooling**

Import `excels/interview_profiles.xlsx` with `@oai/artifact-tool` and inspect:

```javascript
await workbook.inspect({
  kind: "table",
  range: "Interviews!A1:DO3",
  include: "values,formulas",
  tableMaxRows: 3,
  tableMaxCols: 119,
});
```

Confirm:

- exactly one worksheet named `Interviews`;
- used range ends at row 3;
- 119 headers remain in the approved order;
- rows 2 and 3 contain IDs 1 and 2;
- sources are `interview_1.mp3` and `interview_2.mp3`;
- transcript links point to the correct relative files; and
- all expected blank-field checks from Task 6 remain blank.

- [ ] **Step 4: Scan for workbook formula errors**

```javascript
await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 300 },
  summary: "final formula error scan",
});
```

Expected: zero matches.

- [ ] **Step 5: Render every horizontal workbook section**

Render all three populated rows in these ranges:

```text
A1:Q3
R1:AZ3
BA1:DO3
```

Inspect each image at readable scale. Confirm:

- headers remain readable and aligned;
- populated answers are visible without destructive clipping;
- metadata and transcript links are visible;
- row formatting matches the template; and
- no data appears outside the intended three rows.

- [ ] **Step 6: Run final repository checks**

```powershell
git diff --check
git status --short
```

Confirm only intended source/test/document changes are tracked and the supplied
audio plus generated transcripts/workbook remain ignored or untracked as
designed.

- [ ] **Step 7: Report final artifacts**

Return clickable links to:

- `excels/interview_profiles.xlsx`;
- `audio_transcripts/interview_000001_transcript.txt`; and
- `audio_transcripts/interview_000002_transcript.txt`.

Report the fresh test count and structural workbook checks. Do not claim
completion unless Tasks 1-7 and the final verification commands have succeeded.

# Interview Transcriber Project Skeleton Implementation Plan

> **For agentic workers:** Execute the checked steps in order and verify each
> deliverable before continuing.

**Goal:** Create a shallow, documented Python project scaffold without
implementing application behavior.

**Architecture:** Keep source modules directly under `src/`, with one module
per future pipeline responsibility. Keep tests and generated transcript/Excel
artifacts in separate root-level directories.

**Tech Stack:** Python 3.12 virtual environment, faster-whisper, openpyxl,
standard-library verification commands.

## Global Constraints

- Do not add executable application behavior.
- Keep the directory structure one level deep.
- Every source module contains only a descriptive module docstring.
- Do not download or install the heavy runtime dependencies while scaffolding.

---

### Task 1: Source and Artifact Layout

**Files:**

- Create: `src/main.py`
- Create: `src/models.py`
- Create: `src/transcriber.py`
- Create: `src/speaker_assignment.py`
- Create: `src/qa_pairing.py`
- Create: `src/excel_exporter.py`
- Create: `src/pipeline.py`
- Create: `tests/.gitkeep`
- Create: `audio_transcripts/.gitkeep`
- Create: `excels/.gitkeep`

**Interfaces:**

- Consumes: The responsibilities and workflow documented in `docs/README.md`.
- Produces: Comment-only placeholders for each future pipeline component.

- [ ] Create each source file with a module docstring that names its future
      responsibility:

```python
# src/main.py
"""Provide the future command-line entry point for the interview transcriber."""

# src/models.py
"""Define the future transcript segment and interview Q&A data models."""

# src/transcriber.py
"""Convert interview audio into timestamped transcript segments in the future."""

# src/speaker_assignment.py
"""Assign assumed interviewer and candidate roles to transcript segments."""

# src/qa_pairing.py
"""Pair future interviewer questions with their candidate answers."""

# src/excel_exporter.py
"""Export future interview Q&A and full transcript data to an Excel workbook."""

# src/pipeline.py
"""Coordinate the future transcription, grouping, pairing, and export workflow."""
```

- [ ] Create the three root-level artifact/test directories with `.gitkeep`
      placeholders.
- [ ] Run `python -m compileall -q src` and confirm exit code 0.
- [ ] Run a token scan over `src/*.py` and confirm no function, class, import,
      or executable entry-point statements exist.

### Task 2: Environment Files and Virtual Environment

**Files:**

- Create: `requirements.txt`
- Create: `.gitignore`
- Create locally and ignore: `.venv/`

**Interfaces:**

- Consumes: Python 3.12 and the dependencies named in the README.
- Produces: A reproducible dependency list and an isolated local Python
  environment.

- [ ] Add `faster-whisper` and `openpyxl` to `requirements.txt`.

```text
faster-whisper
openpyxl
```

- [ ] Ignore `.venv/`, Python caches, and generated files while preserving
      `.gitkeep` files in artifact directories.

```gitignore
.venv/
__pycache__/
*.py[cod]

audio_transcripts/*
!audio_transcripts/.gitkeep

excels/*
!excels/.gitkeep
```

- [ ] Create `.venv` with the available Python 3.12 interpreter.
- [ ] Run `.venv\Scripts\python.exe --version` and confirm Python 3.12.
- [ ] Run `.venv\Scripts\python.exe -m pip --version` and confirm pip is
      available.
- [ ] Run `git check-ignore .venv audio_transcripts/example.txt
      excels/example.xlsx` and confirm all generated paths are ignored.

### Task 3: README Setup Documentation

**Files:**

- Modify: `docs/README.md`

**Interfaces:**

- Consumes: The directory structure and environment files from Tasks 1-2.
- Produces: Setup instructions for Windows PowerShell and macOS/Linux plus the
  future CLI path.

- [ ] Add a current-status note stating that the repository is a scaffold and
      the application is not implemented yet.

```markdown
> **Current status:** This repository contains the project skeleton only. The
> transcription and export workflow has not been implemented yet.
```

- [ ] Document the root-level folder layout and each directory's purpose.

```markdown
## Project Structure

- `src/` - future application modules
- `tests/` - automated tests added as behavior is implemented
- `audio_transcripts/` - generated transcript artifacts
- `excels/` - generated Excel workbooks
```

- [ ] Add Windows PowerShell commands to create, activate, install from
      `requirements.txt`, and deactivate `.venv`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
deactivate
```

- [ ] Add equivalent macOS/Linux commands.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
deactivate
```

- [ ] Change the future run command to
      `python src/main.py interview.mp3 excels/interview_results.xlsx`.
- [ ] Run a README command/path consistency scan and confirm every documented
      project path exists.
- [ ] Run `git diff --check` and confirm no whitespace errors.

### Task 4: Final Verification

**Files:**

- Verify all files created or modified by Tasks 1-3.

**Interfaces:**

- Consumes: The completed scaffold.
- Produces: Evidence that the project structure and environment are usable
  without claiming unimplemented application behavior.

- [ ] Run `.venv\Scripts\python.exe -m compileall -q src`.
- [ ] Parse every `src/*.py` file with Python's `ast` module and confirm all
      seven modules contain only a single module docstring.
- [ ] Run `git status --short` and inspect the complete change set.
- [ ] Compare the final tree against `docs/PROJECT_SKELETON_DESIGN.md`.

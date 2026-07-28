# Interview Transcriber Project Skeleton

## Scope

Create only the folders, placeholder files, virtual environment, and setup
documentation for the MVP. Do not implement transcription, speaker assignment,
question-and-answer pairing, pipeline behavior, or Excel generation.

## Layout

```text
interview_transcriber/
├── src/
│   ├── main.py
│   ├── models.py
│   ├── transcriber.py
│   ├── speaker_assignment.py
│   ├── qa_pairing.py
│   ├── excel_exporter.py
│   └── pipeline.py
├── tests/
├── audio_transcripts/
├── excels/
├── docs/
│   └── README.md
├── requirements.txt
└── .gitignore
```

Each Python file will contain only a module docstring explaining its intended
future responsibility. The three non-source directories will contain a small
placeholder file so Git preserves them.

## Environment and Documentation

Create `.venv` at the repository root and exclude it from Git. Add the intended
runtime dependencies (`faster-whisper` and `openpyxl`) to `requirements.txt`.
Update the README with commands for creating, activating, installing, and
deactivating the virtual environment on Windows PowerShell and macOS/Linux.

The documented future entry point will reflect the shallow source layout:

```text
python src/main.py interview.mp3 excels/interview_results.xlsx
```

## Verification

Verify that the expected files and folders exist, the placeholder Python files
contain no executable application behavior, `.venv` uses the available Python
interpreter, and Git ignores the virtual environment and generated artifacts.

# Interview Transcriber MVP

This local command-line tool transcribes an interview, maps answers to the
approved interview-profile fields, writes a timestamped text transcript, and
creates or updates one row in an Excel workbook. It uses `faster-whisper` and
`openpyxl`; no cloud service, paid API, frontend, or database is involved.

## Run it

From the repository root in Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src/main.py Interview_audios excels/interview_profiles.xlsx
```

The first command run that uses a given Whisper model downloads that model
(the default is `small.en`). After it is cached, transcription runs locally on
your machine. Use `--model`, `--device`, and `--compute-type` to select a
different local Whisper configuration.

The input can be one supported audio file or a directory containing MP3, WAV,
M4A, MP4, or FLAC files. The directory command above processes supported files
in a stable filename order. Other options are:

```text
--template excels/interview_profiles_template.xlsx
--transcript-dir audio_transcripts
--model small.en
--device cpu
--compute-type int8
```

## Outputs and repeat runs

The workbook is created at the supplied workbook path (for example,
`excels/interview_profiles.xlsx`). Each full transcript is written to
`audio_transcripts/interview_000001_transcript.txt` and linked from its workbook
row. The generated workbook and transcripts are local output artifacts.

Running the same source-audio filename again upserts its existing workbook row
and transcript instead of adding a duplicate row. Fields not asked in the new
interview are deliberately left blank; updating a row clears previously mapped
profile fields that are now unasked.

## Scope

The MVP assumes a clear two-person interview where the interviewer generally
speaks first and speakers mostly alternate. It does not provide advanced
speaker diarization, speaker recognition, or reliable handling of frequent
overlap and interruptions.

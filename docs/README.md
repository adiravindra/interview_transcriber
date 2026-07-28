# Interview Transcriber MVP

> **Current status:** This repository contains the project skeleton only. The
> transcription and export workflow has not been implemented yet.

## Overview

The Interview Transcriber MVP is a Python command-line application that converts a recorded interview into a structured Excel file.

It uses free, locally running tools and does not require a frontend, paid API, cloud service, or database.

## What the MVP Does

The application will:

1. Accept an interview audio file.
2. Convert the conversation into text.
3. Add timestamps to the transcript.
4. Approximate which segments belong to the interviewer and candidate.
5. Pair interviewer questions with candidate answers.
6. Append one row for the interview to a shared Excel worksheet.
7. Save the full conversation as a linked text transcript.

## Workflow

```text
Interview audio
      ↓
Speech-to-text transcription
      ↓
Speaker and conversation grouping
      ↓
Question-and-answer pairing
      ↓
Excel report
```

## Technologies

* **Python** for the application
* **faster-whisper** for local audio transcription
* **openpyxl** for Excel file creation
* **FFmpeg** for processing common audio formats

## Input

The application will accept recorded interview files such as:

* MP3
* WAV
* M4A
* MP4
* FLAC

## Output

The application will maintain one cumulative Excel workbook with a single
worksheet. Each processed interview will be appended as one row.

Each interview receives an auto-incrementing numeric `Interview ID`, similar to
a database primary key. The original audio filename is kept in its own column.
Because the MVP uses a standardized set of interview questions, each question
will have a dedicated column and the corresponding cell will contain the
candidate's complete answer.

| Interview ID | Source Audio | Transcript | Tell me about yourself. | Describe your previous role. |
| -----------: | ------------ | ---------- | --------------------------- | ---------------------------- |
| 1 | jane_doe.mp3 | interview_000001_transcript.txt | I recently graduated... | I worked as... |
| 2 | john_smith.wav | interview_000002_transcript.txt | I have five years... | My previous role... |

Question columns will be finalized when the standardized interview is
provided. New interviews will reuse those columns instead of creating a new
worksheet.

### Linked Transcript

The complete timestamped conversation will be saved separately as a plain-text
file under `audio_transcripts/`. Transcript filenames will be based on the
generated Interview ID:

```text
audio_transcripts/interview_000001_transcript.txt
```

The `Transcript` cell in the Excel row will link to the matching text file so
the full interview can be opened directly from the workbook.

## Running the Application

The planned command-line entry point will be:

```bash
python src/main.py interview.mp3 excels/interview_results.xlsx
```

This command will become available after the MVP behavior is implemented.

## MVP Assumptions

To keep the first version simple:

* The recording contains one interviewer and one candidate.
* The interviewer speaks first.
* The speakers generally alternate.
* The audio is reasonably clear.
* The interview does not contain frequent interruptions or overlapping speech.

The MVP will not perform advanced speaker recognition. Speaker roles will be approximated using the order of the conversation.

## Project Structure

* `docs/` - project documentation and implementation notes
* `src/` - future application modules
* `tests/` - automated tests added as behavior is implemented
* `audio_transcripts/` - generated transcript artifacts
* `excels/` - the clean workbook template and generated Excel workbooks

## Environment Setup

Python 3.12 is recommended.

### Windows PowerShell

Create and activate the virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the project dependencies:

```powershell
python -m pip install -r requirements.txt
```

Deactivate the environment when finished:

```powershell
deactivate
```

### macOS and Linux

Create and activate the virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the project dependencies:

```bash
python -m pip install -r requirements.txt
```

Deactivate the environment when finished:

```bash
deactivate
```

## Definition of Done

The MVP is complete when it can:

* Process an interview audio file locally
* Generate a timestamped transcript
* Create approximate question-and-answer pairs
* Append each interview as one row in a shared Excel worksheet
* Store standardized question responses in dedicated columns
* Link each Excel row to its full timestamped text transcript
* Run without a frontend or paid service

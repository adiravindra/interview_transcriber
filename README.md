# Interview Transcriber MVP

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
6. Export the results to an Excel workbook.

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

The generated Excel workbook will contain two worksheets.

### Interview Q&A

This sheet organizes the interview into questions and answers.

| Question # | Interviewer Question         | Candidate Answer        | Start Time |
| ---------: | ---------------------------- | ----------------------- | ---------- |
|          1 | Tell me about yourself.      | I recently graduated... | 00:00:08   |
|          2 | Describe your previous role. | I worked as...          | 00:01:12   |

### Full Transcript

This sheet contains the complete timestamped conversation.

| Start    | End      | Assumed Speaker | Transcript              |
| -------- | -------- | --------------- | ----------------------- |
| 00:00:02 | 00:00:07 | Interviewer     | Tell me about yourself. |
| 00:00:08 | 00:00:30 | Candidate       | I recently graduated... |

## Running the Application

```bash
python main.py interview.mp3 interview_results.xlsx
```

## MVP Assumptions

To keep the first version simple:

* The recording contains one interviewer and one candidate.
* The interviewer speaks first.
* The speakers generally alternate.
* The audio is reasonably clear.
* The interview does not contain frequent interruptions or overlapping speech.

The MVP will not perform advanced speaker recognition. Speaker roles will be approximated using the order of the conversation.

## Definition of Done

The MVP is complete when it can:

* Process an interview audio file locally
* Generate a timestamped transcript
* Create approximate question-and-answer pairs
* Export the results into a readable Excel workbook
* Run without a frontend or paid service

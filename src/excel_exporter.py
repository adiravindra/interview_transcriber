"""Safely upsert mapped interview answers into the approved workbook template."""

from __future__ import annotations

from copy import copy
import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from openpyxl import load_workbook

from models import InterviewRecord


TEMPLATE_SHEET = "Interviews"
METADATA_HEADERS = ("Interview ID", "Source Audio", "Transcript Link")
_PROFILE_START_COLUMN = 4
_PROFILE_END_COLUMN = 119
_APPROVED_HEADERS_SHA256 = "11bba874934518dfd2a4c6217e797df9ccb3664bc11abd1237d2fe3b71af56e8"
_APPROVED_TEMPLATE_SHA256 = "67757dc665ce63798e7e5b3a38dabc340d8d4c2046bb15adfa6980e0e7b77249"


def _headers(sheet) -> tuple[str, ...]:
    return tuple(cell.value for cell in sheet[1])


def _headers_fingerprint(headers: tuple[str, ...]) -> str:
    if not all(isinstance(header, str) for header in headers):
        return ""
    return hashlib.sha256("\x1f".join(headers).encode("utf-8")).hexdigest()


def validate_headers(
    headers: tuple[str, ...],
    expected_headers: tuple[str, ...],
) -> None:
    """Raise when a workbook does not match the immutable approved schema."""
    if (
        len(headers) != 119
        or headers[:3] != METADATA_HEADERS
        or _headers_fingerprint(expected_headers) != _APPROVED_HEADERS_SHA256
        or headers != expected_headers
    ):
        raise ValueError("Workbook schema must contain the approved 119 headers.")


def _load_approved_headers(template_path: Path) -> tuple[str, ...]:
    template_fingerprint = hashlib.sha256(template_path.read_bytes()).hexdigest()
    if template_fingerprint != _APPROVED_TEMPLATE_SHA256:
        raise ValueError("Workbook must use the approved template.")
    workbook = load_workbook(template_path, read_only=True)
    try:
        if workbook.sheetnames != [TEMPLATE_SHEET]:
            raise ValueError("Workbook schema must contain exactly one Interviews worksheet.")
        headers = _headers(workbook[TEMPLATE_SHEET])
        validate_headers(headers, headers)
        return headers
    finally:
        workbook.close()


def load_profile_headers(template_path: Path) -> tuple[str, ...]:
    """Return the exact writable profile headers from the approved template."""
    return _load_approved_headers(Path(template_path))[len(METADATA_HEADERS) :]


def _load_target_workbook(template_path: Path, workbook_path: Path):
    return load_workbook(workbook_path if workbook_path.exists() else template_path)


def _validated_sheet(workbook, expected_headers: tuple[str, ...]):
    if workbook.sheetnames != [TEMPLATE_SHEET]:
        raise ValueError("Workbook schema must contain exactly one Interviews worksheet.")
    sheet = workbook[TEMPLATE_SHEET]
    validate_headers(_headers(sheet), expected_headers)
    return sheet


def _existing_row_and_next_id(sheet, source_audio: str) -> tuple[int | None, int]:
    existing_row: int | None = None
    maximum_id = 0
    for row in range(2, sheet.max_row + 1):
        source = sheet.cell(row, 2).value
        if source == source_audio and existing_row is None:
            existing_row = row
        value = sheet.cell(row, 1).value
        if isinstance(value, int) and not isinstance(value, bool) and value > maximum_id:
            maximum_id = value
    if existing_row is not None:
        existing_id = sheet.cell(existing_row, 1).value
        if isinstance(existing_id, int) and not isinstance(existing_id, bool) and existing_id > 0:
            return existing_row, existing_id
        return existing_row, maximum_id + 1
    return None, maximum_id + 1


def _next_append_row(sheet) -> int:
    """Return the row after real data, ignoring a styled blank template row."""
    populated_rows = (
        row
        for row in range(2, sheet.max_row + 1)
        if any(sheet.cell(row, column).value is not None for column in range(1, _PROFILE_END_COLUMN + 1))
    )
    return max(populated_rows, default=1) + 1


def resolve_interview_id(
    template_path: Path,
    workbook_path: Path,
    source_audio: str,
) -> int:
    """Return the existing source ID or the next available positive ID."""
    template_path = Path(template_path)
    workbook_path = Path(workbook_path)
    expected_headers = _load_approved_headers(template_path)
    workbook = _load_target_workbook(template_path, workbook_path)
    try:
        sheet = _validated_sheet(workbook, expected_headers)
        _row, interview_id = _existing_row_and_next_id(sheet, source_audio)
        return interview_id
    finally:
        workbook.close()


def _copy_row_style(sheet, source_row: int, target_row: int) -> None:
    for column in range(1, _PROFILE_END_COLUMN + 1):
        source = sheet.cell(source_row, column)
        target = sheet.cell(target_row, column)
        target._style = copy(source._style)


def _relative_link(workbook_path: Path, transcript_path: Path) -> str:
    return os.path.relpath(transcript_path, start=workbook_path.parent).replace("\\", "/")


def _atomic_save(workbook, workbook_path: Path) -> None:
    workbook_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    replaced = False
    try:
        with NamedTemporaryFile(delete=False, dir=workbook_path.parent, suffix=".xlsx") as temporary:
            temporary_path = Path(temporary.name)
        workbook.save(temporary_path)
        os.replace(temporary_path, workbook_path)
        replaced = True
    finally:
        if temporary_path is not None and not replaced and temporary_path.exists():
            temporary_path.unlink()


def upsert_interview(
    template_path: Path,
    workbook_path: Path,
    record: InterviewRecord,
    transcript_path: Path,
) -> int:
    """Append or replace one source-audio row and atomically save the workbook."""
    template_path = Path(template_path)
    workbook_path = Path(workbook_path)
    transcript_path = Path(transcript_path)
    expected_headers = _load_approved_headers(template_path)
    protected_headers = set(record.answers).intersection(METADATA_HEADERS)
    if protected_headers:
        raise ValueError(f"Protected workbook field: {sorted(protected_headers)[0]}")
    unknown_headers = set(record.answers).difference(expected_headers)
    if unknown_headers:
        raise ValueError(f"Unknown workbook field: {sorted(unknown_headers)[0]}")

    workbook = _load_target_workbook(template_path, workbook_path)
    try:
        sheet = _validated_sheet(workbook, expected_headers)
        existing_row, interview_id = _existing_row_and_next_id(sheet, record.source_audio)
        row = existing_row if existing_row is not None else _next_append_row(sheet)
        if existing_row is None:
            _copy_row_style(sheet, 2, row)
        else:
            for column in range(_PROFILE_START_COLUMN, _PROFILE_END_COLUMN + 1):
                sheet.cell(row, column).value = None

        sheet.cell(row, 1).value = interview_id
        sheet.cell(row, 2).value = record.source_audio
        transcript_cell = sheet.cell(row, 3)
        transcript_cell.value = "Open transcript"
        transcript_cell.hyperlink = _relative_link(workbook_path, transcript_path)
        for header, value in record.answers.items():
            sheet.cell(row, expected_headers.index(header) + 1).value = value

        _atomic_save(workbook, workbook_path)
        return interview_id
    finally:
        workbook.close()

# Interview Workbook Template Design

## Purpose

Create a clean Excel template based on `John Test profile.xlsx` while applying
the Interview Transcriber MVP's cumulative-output requirements. The workbook
will contain no personal data.

## Workbook Structure

- File: `excels/interview_profiles_template.xlsx`
- Worksheet: `Interviews`
- Records: one interview per row
- Columns: 119 total
- Template state: header-only, with row 2 ready for the first interview

The first three columns will be:

1. `Interview ID`
2. `Source Audio`
3. `Transcript Link`

The reference workbook's original `ID` column becomes `Interview ID`. The other
116 reference headers remain unchanged and in their original order after the
two new source/link columns.

## Transcript Convention

`Interview ID` will act as the numeric primary key. The application will link
the `Transcript Link` cell to a matching file such as:

```text
audio_transcripts/interview_000001_transcript.txt
```

The template will contain no link values because it contains no interview
records.

## Formatting

- Preserve the reference's single-sheet layout, Calibri 11 body font, bold
  centered headers, and thin borders.
- Wrap long header labels and set practical column widths.
- Freeze the header row and first three metadata columns.
- Leave the sheet gridlines visible, matching the reference.
- Do not add charts, dashboards, sample profile data, or additional worksheets.

## Verification

- Confirm the workbook contains exactly one worksheet and 119 headers.
- Confirm the first three headers and all 116 preserved reference headers are
  in the specified order.
- Confirm there are no data records or copied personal data.
- Inspect key ranges and scan for formula errors.
- Render the worksheet in sections and visually check header readability,
  borders, alignment, and blank data cells.

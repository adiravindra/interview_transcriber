# Interview Workbook Template Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a clean, verified Excel template that preserves the reference
profile schema and adds the Interview Transcriber metadata fields.

**Architecture:** A single JavaScript builder imports the reference workbook,
extracts its 117 headers, creates a new one-sheet workbook without an Excel
Table object, and exports the formatted 119-column template. The same builder
inspects and renders the result for structural and visual verification.

**Tech Stack:** Node.js, `@oai/artifact-tool` 2.8.6+, Excel `.xlsx`.

## Global Constraints

- Use the supplied `John Test profile.xlsx` only as a schema/style reference.
- Do not copy the John Test data row or any other personal data.
- Create exactly one worksheet named `Interviews`.
- Use exactly 119 columns and no data records.
- Do not create charts, dashboards, or additional worksheets.
- Save the final workbook as `excels/interview_profiles_template.xlsx`.

---

### Task 1: Extract and Validate the Reference Schema

**Files:**

- Create: `.codex-spreadsheet/build_template.mjs`
- Read: `C:/Users/adith/Downloads/John Test profile.xlsx`

**Interfaces:**

- Consumes: `Sheet1!A1:DM1` from the reference workbook.
- Produces: a 119-item `headers` array beginning with `Interview ID`,
  `Source Audio`, and `Transcript Link`.

- [ ] **Step 1: Import the reference and validate its headers**

```js
const input = await FileBlob.load(referencePath);
const reference = await SpreadsheetFile.importXlsx(input);
const sourceHeaders =
  reference.worksheets.getItem("Sheet1").getRange("A1:DM1").values[0];

if (sourceHeaders.length !== 117 || sourceHeaders[0] !== "ID") {
  throw new Error("Reference schema does not match the inspected workbook.");
}

const headers = [
  "Interview ID",
  "Source Audio",
  "Transcript Link",
  ...sourceHeaders.slice(1),
];

if (headers.length !== 119) {
  throw new Error(`Expected 119 output headers, received ${headers.length}.`);
}
```

- [ ] **Step 2: Run the builder and verify schema assertions**

Run:

```powershell
node .codex-spreadsheet/build_template.mjs
```

Expected: the schema validation completes without an exception.

### Task 2: Build and Format the Template

**Files:**

- Modify: `.codex-spreadsheet/build_template.mjs`
- Create:
  `excels/interview_profiles_template.xlsx`

**Interfaces:**

- Consumes: the validated 119-item `headers` array.
- Produces: worksheet `Interviews` with formatted range `A1:DO2` and no Excel
  Table object.

- [ ] **Step 1: Create the header row and blank first record row**

```js
const workbook = Workbook.create();
const sheet = workbook.worksheets.add("Interviews");
sheet.getRange("A1:DO2").values = [
  headers,
  Array(119).fill(null),
];
```

- [ ] **Step 2: Match the reference style and improve navigation**

```js
sheet.getRange("A1:DO2").format = {
  fill: "#FFFFFF",
  font: { typeface: "Calibri", fontSize: 11 },
  borders: { preset: "all", style: "thin", color: "#A6A6A6" },
};
sheet.getRange("A1:DO1").format = {
  fill: "#FFFFFF",
  font: { bold: true, color: "#000000", typeface: "Calibri", fontSize: 11 },
  borders: { preset: "all", style: "thin", color: "#000000" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  wrapText: true,
};
sheet.getRange("A1:DO1").format.rowHeight = 60;
sheet.getRange("A1:A1").format.columnWidth = 14;
sheet.getRange("B1:B1").format.columnWidth = 24;
sheet.getRange("C1:C1").format.columnWidth = 38;
sheet.getRange("D1:DO1").format.columnWidth = 22;
sheet.freezePanes.freezeRows(1);
sheet.freezePanes.freezeColumns(3);
sheet.showGridLines = true;
```

- [ ] **Step 3: Export the final workbook**

```js
await fs.mkdir("excels", { recursive: true });
const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save("excels/interview_profiles_template.xlsx");
```

Expected: one `.xlsx` file is saved at the specified output path.

### Task 3: Inspect and Visually Verify

**Files:**

- Modify: `.codex-spreadsheet/build_template.mjs`
- Verify:
  `excels/interview_profiles_template.xlsx`

**Interfaces:**

- Consumes: the built workbook in memory.
- Produces: compact inspection output and three temporary PNG renders.

- [ ] **Step 1: Inspect the beginning and end of the worksheet**

```js
console.log((await workbook.inspect({
  kind: "region",
  range: "Interviews!A1:L2",
  include: "values,formulas",
  tableMaxRows: 2,
  tableMaxCols: 12,
})).ndjson);

console.log((await workbook.inspect({
  kind: "region",
  range: "Interviews!CZ1:DO2",
  include: "values,formulas",
  tableMaxRows: 2,
  tableMaxCols: 16,
})).ndjson);
```

- [ ] **Step 2: Scan for formula errors**

```js
console.log((await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 300 },
  summary: "final formula error scan",
})).ndjson);
```

Expected: zero formula-error matches.

- [ ] **Step 3: Render the complete sheet in readable sections**

```js
for (const [name, range] of [
  ["template-start.png", "A1:Q2"],
  ["template-middle.png", "R1:AZ2"],
  ["template-end.png", "BA1:DO2"],
]) {
  const preview = await workbook.render({
    sheetName: "Interviews",
    range,
    scale: 1,
    format: "png",
  });
  await fs.writeFile(
    `${outputDir}/${name}`,
    new Uint8Array(await preview.arrayBuffer()),
  );
}
```

Expected: all headers are legible, there are no data records or personal data,
and borders/alignment are consistent across the worksheet.

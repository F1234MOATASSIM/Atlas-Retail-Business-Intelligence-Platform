# Extraction (ETL Step A)

## 1. Purpose

Read the four heterogeneous sources and store an immutable raw snapshot.
No cleaning is done at this stage: invalid values are kept as they are and
handled in the transform step.

## 2. Design

- `Extractor` (abstract base class) defines the common interface.
  `extract()` calls the source-specific `_read()` and then checks that the
  expected columns are present (Template Method pattern).
- Four concrete extractors: `CsvExtractor`, `ExcelExtractor`,
  `SqliteExtractor`, `HttpExtractor`.
- `CsvExtractor.iter_chunks()` is a generator that reads the CSV in chunks
  (default: 10,000 rows).
- Configuration is a frozen dataclass (`Config`) in `config.py`.
- Run results are frozen dataclasses (`ExtractionResult`, `RunResult`).
- `@timed` decorator logs the duration and status of the extraction.
- Logs are structured (one JSON object per line) in `logs/etl.log`.

## 3. HTTP behaviour

| Parameter | Value | Config field |
|---|---|---|
| Timeout | 5 s | `http_timeout_s` |
| Maximum attempts | 3 | `http_max_retries` |
| Wait between attempts | 1 s, then 2 s | `http_backoff_s` |

Retries only happen for transient errors (connection error, timeout,
HTTP 500/502/503/504). Other errors (for example 404) fail immediately.

## 4. Error handling

| Situation | Exception | Message example |
|---|---|---|
| File does not exist | `SourceNotFoundError` | `[products] file not found: ...` |
| Missing columns / invalid content | `IncompatibleSourceError` | `[stores] missing columns: ['phone']` |
| API unreachable after retries | `HttpExtractionError` | `[stores] failed after 3 attempts ...` |

All sources are extracted in memory first. If one fails, nothing is written:
no incomplete snapshot is created.

## 5. Raw snapshots

- Folder: `data/raw/<YYYYMMDDTHHMMSSZ>_<run_id>/`
- Format: Parquet (PyArrow).
- A new folder is created at each run (`exist_ok=False`); existing
  snapshots are never modified.
- Snapshot files are set read-only.
- The original source files are never modified (SQLite is opened in
  read-only mode).

## 6. Metadata (`metadata.json`)

For each source: `run_id`, `source_name`, `extracted_at` (UTC ISO
timestamp), `row_count`, `snapshot_file`, `duration_s`.

## 7. Verification performed

| Test | Result |
|---|---|
| Missing file (`products.xlsx` renamed) | `file not found`, no snapshot |
| Missing column (`phone` added to expected stores columns) | `missing columns`, no snapshot |
| API stopped | 2 retries, then `failed after 3 attempts`, no snapshot |
| Two successive runs | Two distinct snapshot folders, none overwritten |
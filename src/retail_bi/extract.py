# Responsable de la partie Extraction (E) du processus ETL
# Ses principales missions sont :
# 1. Lire les données depuis quatre sources différentes.
# 2. Vérifier que les colonnes obligatoires existent.
# 3. Gérer les erreurs de lecture et de connexion.
# 4. Réessayer les connexions HTTP en cas d'erreurs temporaires.
# 5. Sauvegarder les données au format Parquet.
# 6. Créer un fichier de métadonnées pour garder une trace des extractions.
import json
import logging
import sqlite3
import time
import uuid
import zipfile
from abc import ABC, abstractmethod
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import pandas as pd
import requests

from .config import EXPECTED_COLUMNS, Config
from .exceptions import (
    ExtractionError,
    HttpExtractionError,
    IncompatibleSourceError,
    SourceNotFoundError,
)
from .utils import log_event, timed


@dataclass(frozen=True)
class ExtractionResult:
    """Metadata of one extracted source (what the spec asks to record)."""
    run_id: str
    source_name: str
    extracted_at: str          # ISO timestamp, UTC
    row_count: int
    snapshot_file: str
    duration_s: float


@dataclass(frozen=True)
class RunResult:
    """Result of a full extraction run."""
    run_id: str
    snapshot_dir: Path
    results: tuple[ExtractionResult, ...]




# l'interface Extractor
class Extractor(ABC):
    """Common interface of all source extractors."""

    def __init__(self, source_name: str) -> None:
        self.source_name = source_name
        self.expected_columns = EXPECTED_COLUMNS[source_name]

    @abstractmethod
    def _read(self) -> pd.DataFrame:
        """Read the source and return a DataFrame (implemented per source)."""

    def extract(self) -> pd.DataFrame:
        df = self._read()
        missing = self.expected_columns - set(df.columns)
        if missing:
            raise IncompatibleSourceError(
                f"[{self.source_name}] missing columns: {sorted(missing)}"
            )
        return df


def _check_file_exists(source_name: str, path: Path) -> None:
    if not path.is_file():
        raise SourceNotFoundError(f"[{source_name}] file not found: {path}")




# extracteurs CSV, Excel, SQLite
class CsvExtractor(Extractor):
    def __init__(self, source_name: str, path: Path, chunk_size: int) -> None:
        super().__init__(source_name)
        self.path = path
        self.chunk_size = chunk_size

    def iter_chunks(self) -> Iterator[pd.DataFrame]:
        """Generator: yield the CSV by pieces of `chunk_size` rows."""
        _check_file_exists(self.source_name, self.path)
        try:
            yield from pd.read_csv(self.path, chunksize=self.chunk_size)
        except (pd.errors.ParserError, pd.errors.EmptyDataError,
                UnicodeDecodeError) as exc:
            raise IncompatibleSourceError(
                f"[{self.source_name}] unreadable CSV: {exc}"
            ) from exc

    def _read(self) -> pd.DataFrame:
        chunks = list(self.iter_chunks())
        if not chunks:
            raise IncompatibleSourceError(f"[{self.source_name}] CSV is empty")
        return pd.concat(chunks, ignore_index=True)


class ExcelExtractor(Extractor):
    def __init__(self, source_name: str, path: Path) -> None:
        super().__init__(source_name)
        self.path = path

    def _read(self) -> pd.DataFrame:
        _check_file_exists(self.source_name, self.path)
        try:
            return pd.read_excel(self.path)
        except (ValueError, zipfile.BadZipFile) as exc:
            raise IncompatibleSourceError(
                f"[{self.source_name}] unreadable Excel file: {exc}"
            ) from exc


class SqliteExtractor(Extractor):
    def __init__(self, source_name: str, path: Path, table: str) -> None:
        super().__init__(source_name)
        self.path = path
        self.table = table

    def _read(self) -> pd.DataFrame:
        _check_file_exists(self.source_name, self.path)
        # mode=ro: read-only, so the original database can never be modified
        uri = f"{self.path.as_uri()}?mode=ro"
        try:
            # closing(): the connection is always closed (context manager)
            with closing(sqlite3.connect(uri, uri=True)) as conn:
                return pd.read_sql(f"SELECT * FROM {self.table}", conn)
        except (sqlite3.Error, pd.errors.DatabaseError) as exc:
            raise IncompatibleSourceError(
                f"[{self.source_name}] cannot read table "
                f"'{self.table}': {exc}"
            ) from exc



# extracteur HTTP (timeout + retries limités)
TRANSIENT_STATUS = {500, 502, 503, 504}


class HttpExtractor(Extractor):
    def __init__(self, source_name: str, url: str, timeout_s: float,
                 max_retries: int, backoff_s: float) -> None:
        super().__init__(source_name)
        self.url = url
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self.backoff_s = backoff_s

    def _read(self) -> pd.DataFrame:
        last_error: Exception | None = None

        for attempt in range(1, self.max_retries + 1):
            try:
                response = requests.get(self.url, timeout=self.timeout_s)
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_error = exc                      # transient: retry
            else:
                if response.status_code in TRANSIENT_STATUS:
                    last_error = HttpExtractionError(
                        f"HTTP {response.status_code}"
                    )                                 # transient: retry
                elif response.ok:
                    return self._to_dataframe(response)
                else:                                 # 4xx: do NOT retry
                    raise HttpExtractionError(
                        f"[{self.source_name}] HTTP {response.status_code} "
                        f"on {self.url}"
                    )

            if attempt < self.max_retries:
                log_event("http_retry", level=logging.WARNING,
                          source=self.source_name, attempt=attempt,
                          error=str(last_error))
                time.sleep(self.backoff_s * attempt)

        raise HttpExtractionError(
            f"[{self.source_name}] failed after {self.max_retries} "
            f"attempts on {self.url}: {last_error}"
        ) from last_error

    def _to_dataframe(self, response: requests.Response) -> pd.DataFrame:
        try:
            data = response.json()
        except ValueError as exc:
            raise IncompatibleSourceError(
                f"[{self.source_name}] response is not valid JSON"
            ) from exc
        if not isinstance(data, list) or not data:
            raise IncompatibleSourceError(
                f"[{self.source_name}] expected a non-empty JSON list"
            )
        return pd.DataFrame(data)



# bloc 5 : snapshots Parquet immuables
class SnapshotWriter:
    """Write the raw Parquet snapshot of one run (never overwrites)."""

    def __init__(self, raw_dir: Path, run_id: str, started_at: datetime) -> None:
        stamp = started_at.strftime("%Y%m%dT%H%M%SZ")
        self.run_id = run_id
        self.folder = raw_dir / f"{stamp}_{run_id}"
        self.folder.mkdir(parents=True, exist_ok=False)
        self._results: list[ExtractionResult] = []

    def write(self, source_name: str, df: pd.DataFrame,
              extracted_at: datetime, duration_s: float) -> ExtractionResult:
        path = self.folder / f"{source_name}.parquet"
        df.to_parquet(path, index=False, engine="pyarrow")
        path.chmod(0o444)                      # read-only = immutable

        result = ExtractionResult(
            run_id=self.run_id,
            source_name=source_name,
            extracted_at=extracted_at.isoformat(),
            row_count=len(df),
            snapshot_file=path.name,
            duration_s=round(duration_s, 3),
        )
        self._results.append(result)
        return result

    def write_metadata(self) -> None:
        """Save metadata.json: source, timestamp, row count, run ID."""
        meta_path = self.folder / "metadata.json"
        payload = {"run_id": self.run_id,
                   "sources": [asdict(r) for r in self._results]}
        meta_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        meta_path.chmod(0o444)



# Bloc 6 : assembler le tout
def build_extractors(config: Config) -> list[Extractor]:
    return [
        CsvExtractor("sales", config.sales_file, config.csv_chunk_size),
        ExcelExtractor("products", config.products_file),
        SqliteExtractor("customers", config.customers_file,
                        config.customers_table),
        HttpExtractor("stores", config.stores_url, config.http_timeout_s,
                      config.http_max_retries, config.http_backoff_s),
    ]


@timed
def run_extraction(config: Config) -> RunResult:
    run_id = uuid.uuid4().hex[:8]
    started_at = datetime.now(timezone.utc)
    log_event("extraction_started", run_id=run_id)

    # 1. Extract ALL sources first (in memory).
    #    If one fails, nothing is written: no incomplete snapshot.
    extracted: list[tuple[str, pd.DataFrame, datetime, float]] = []
    for extractor in build_extractors(config):
        t0 = time.perf_counter()
        df = extractor.extract()
        extracted.append((extractor.source_name, df,
                          datetime.now(timezone.utc),
                          time.perf_counter() - t0))
        log_event("source_extracted", run_id=run_id,
                  source=extractor.source_name, rows=len(df))

    # 2. Write the immutable Parquet snapshot.
    writer = SnapshotWriter(config.raw_dir, run_id, started_at)
    results = tuple(writer.write(*item) for item in extracted)
    writer.write_metadata()

    log_event("extraction_finished", run_id=run_id,
              snapshot=str(writer.folder))
    return RunResult(run_id=run_id, snapshot_dir=writer.folder, results=results)

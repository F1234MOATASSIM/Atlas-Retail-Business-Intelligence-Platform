from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from prefect import flow, task
from prefect.cache_policies import NO_CACHE
from prefect.schedules import Cron

from .config import Config
from .exceptions import HttpExtractionError, QualityGateError
from .extract import run_extraction
from .load import load_warehouse
from .transform import run_transform
from .utils import log_event, refresh_lock, setup_logging
from .validate import run_validate


def _is_transient(task, task_run, state) -> bool:
    """Retry only when the API was unreachable (transient error)."""
    try:
        state.result()
    except HttpExtractionError:
        return True
    except Exception:   # any other error is NOT transient: no retry
        return False
    return False


@task(name="extract", retries=2, retry_delay_seconds=10,
      retry_condition_fn=_is_transient, cache_policy=NO_CACHE)
def extract_task(config: Config) -> str:
    run = run_extraction(config)
    log_event("flow_extract_done", run_id=run.run_id,
              rows={r.source_name: r.row_count for r in run.results})
    return str(run.snapshot_dir)


@task(name="transform", cache_policy=NO_CACHE)
def transform_task(config: Config, snapshot_dir: str) -> dict[str, int]:
    result = run_transform(config, Path(snapshot_dir))
    log_event("flow_transform_done", **result.counts)
    return result.counts


@task(name="validate", cache_policy=NO_CACHE)
def validate_task(config: Config, snapshot_dir: str, counts: dict[str, int]) -> str:
    # `counts` is received only to force the order: transform, then validate
    report = run_validate(config, Path(snapshot_dir))
    if not report.publishable:
        raise QualityGateError(f"quality gate failed: {report.failed_checks}")
    return report.snapshot


@task(name="load", cache_policy=NO_CACHE)
def load_task(config: Config, snapshot: str) -> dict:
    result = load_warehouse(config, snapshot)
    return {"database": result.database.name,
            "row_counts": result.row_counts,
            "totals_mad": result.totals_mad}


@flow(name="atlas-retail-refresh", log_prints=True)
def refresh_flow(max_rejection_rate: float | None = None) -> dict:
    """extract -> transform -> validate -> load (one write at a time)."""
    config = Config()
    if max_rejection_rate is not None:      # used by the failure demonstration
        config = replace(config, max_rejection_rate=max_rejection_rate)
    setup_logging(config.logs_dir)

    with refresh_lock(config.warehouse_dir / "refresh.lock"):
        snapshot_dir = extract_task(config)
        counts = transform_task(config, snapshot_dir)
        snapshot = validate_task(config, snapshot_dir, counts)
        published = load_task(config, snapshot)

    print(f"Warehouse published: {published['database']}")
    return published


def serve_daily() -> None:
    """Daily refresh at 06:00, Africa/Casablanca."""
    refresh_flow.serve(
        name="daily-refresh",
        schedule=Cron("0 6 * * *", timezone="Africa/Casablanca"),
    )
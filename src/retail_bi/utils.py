# sert à surveiller et suivre l'exécution
import functools
import json
import logging
import time
from pathlib import Path
from typing import Any, Callable

import os
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

from .exceptions import WarehouseError

# # Créer un système de journalisation
logger = logging.getLogger("retail_bi")


# Configurer les logs pour les afficher dans la console et dans un fichier
def setup_logging(logs_dir: Path) -> None:
    """Send logs to the console and to logs/etl.log."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    if logger.handlers:          # already configured
        return
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    handlers = (
        logging.FileHandler(logs_dir / "etl.log", encoding="utf-8"),
        logging.StreamHandler(),
    )
    for handler in handlers:
        handler.setFormatter(formatter)
        logger.addHandler(handler)


def log_event(event: str, level: int = logging.INFO, **fields: Any) -> None:
    """Write one structured log line (JSON)."""
    logger.log(level, json.dumps({"event": event, **fields}, default=str))


def timed(func: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator: log the duration and status of a function."""
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        start = time.perf_counter()
        status = "ok"
        try:
            return func(*args, **kwargs)
        except Exception:
            status = "failed"
            raise                # the error is NOT hidden
        finally:
            log_event(
                "function_finished",
                function=func.__qualname__,
                status=status,
                duration_s=round(time.perf_counter() - start, 3),
            )
    return wrapper


@contextmanager
def refresh_lock(path: Path) -> Iterator[None]:
    """Prevent two refreshes from writing the warehouse at the same time."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise WarehouseError(
            f"another refresh is running (lock file: {path}). "
            "Delete the file only if you are sure no run is active."
        ) from exc
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(f"pid={os.getpid()} at={datetime.now(timezone.utc).isoformat()}")
        yield
    finally:
        path.unlink(missing_ok=True)
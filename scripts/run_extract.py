import sys
from pathlib import Path

# Make "src/" importable without installing the package
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from retail_bi.config import Config
from retail_bi.exceptions import ExtractionError
from retail_bi.extract import run_extraction
from retail_bi.utils import setup_logging


def main() -> int:
    config = Config()
    setup_logging(config.logs_dir)

    try:
        run = run_extraction(config)
    except ExtractionError as exc:
        print(f"\nEXTRACTION FAILED: {exc}")
        return 1

    print(f"\nRun ID: {run.run_id}")
    print(f"Snapshot: {run.snapshot_dir}")
    for r in run.results:
        print(f"  {r.source_name:<10} {r.row_count:>7} rows  ({r.duration_s}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
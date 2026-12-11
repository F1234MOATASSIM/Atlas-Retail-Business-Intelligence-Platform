import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from retail_bi.config import Config
from retail_bi.exceptions import RetailBIError
from retail_bi.utils import setup_logging
from retail_bi.load import load_warehouse


def main() -> int:
    config = Config()
    setup_logging(config.logs_dir)

    try:
        result = load_warehouse(config)
    except RetailBIError as exc:
        print(f"\nWAREHOUSE ERROR: {exc}")
        return 1

    print(f"\nSnapshot: {result.snapshot}")
    print(f"Run ID: {result.run_id}")
    print(f"Database: {result.database}")
    print(f"Published at: {result.published_at}")

    print("\nWarehouse tables:")
    for table, count in result.row_counts.items():
        print(f"  {table}: {count} rows")

    print("\nFinancial totals (MAD):")
    for name, value in result.totals_mad.items():
        print(f"  {name}: {value}")

    print("\nWAREHOUSE PUBLICATION: SUCCESS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
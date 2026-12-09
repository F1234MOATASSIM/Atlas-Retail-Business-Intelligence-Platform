import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from retail_bi.config import Config
from retail_bi.exceptions import ExtractionError, ValidationError
from retail_bi.transform import run_transform
from retail_bi.utils import setup_logging


def main() -> int:
    config = Config()
    setup_logging(config.logs_dir)

    try:
        result = run_transform(config)
    except (ExtractionError, ValidationError) as exc:
        print(f"\nTRANSFORM FAILED: {exc}")
        return 1

    c = result.counts
    print(f"\nSnapshot: {result.snapshot}")
    print(f"  Raw lines           {c['raw']:>7}")
    print(f"  Duplicates removed  {c['duplicates_removed']:>7}")
    print(f"  Cancelled           {c['cancelled']:>7}")
    print(f"  Rejected            {c['rejected']:>7}")
    print(f"  Accepted            {c['accepted']:>7}")
    total = c["duplicates_removed"] + c["cancelled"] + c["rejected"] + c["accepted"]
    print(f"  Sum of the 4 parts  {total:>7}  ({'OK' if total == c['raw'] else 'MISMATCH'})")

    print("\nRejections by reason:")
    for reason, n in sorted(result.rejection_counts.items()):
        print(f"  {reason:<28} {n:>5}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
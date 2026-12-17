import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from retail_bi.exceptions import RetailBIError
from retail_bi.orchestration import refresh_flow, serve_daily


def main() -> int:
    parser = argparse.ArgumentParser(description="Atlas Retail refresh flow")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--serve", action="store_true",
                       help="start the scheduler (daily at 06:00 Africa/Casablanca)")
    group.add_argument("--demo-failure", action="store_true",
                       help="controlled failure: rejection threshold set to 0.5%%")
    args = parser.parse_args()

    if args.serve:
        serve_daily()
        return 0

    try:
        refresh_flow(max_rejection_rate=0.005 if args.demo_failure else None)
    except RetailBIError as exc:
        print(f"\nFLOW FAILED: {exc}")
        print("The previously published warehouse (if any) is unchanged.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
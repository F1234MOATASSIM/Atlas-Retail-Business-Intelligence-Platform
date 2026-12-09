import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from retail_bi.config import Config
from retail_bi.exceptions import ExtractionError, ValidationError
from retail_bi.utils import setup_logging
from retail_bi.validate import report_path, run_validate


def main() -> int:
    config = Config()
    setup_logging(config.logs_dir)

    try:
        report = run_validate(config)
    except (ExtractionError, ValidationError) as exc:
        print(f"\nVALIDATION ERROR: {exc}")
        return 1

    print(f"\nSnapshot: {report.snapshot}  (run {report.run_id})")
    for check in report.checks:
        status = "OK  " if check.passed else "FAIL"
        print(f"  [{status}] {check.rule:<22} {check.name}")
        if not check.passed or check.detail.startswith(("raw=", "revenue=", "rate=")):
            print(f"           {check.failures} failure(s) {check.detail}")

    n_ok = sum(c.passed for c in report.checks)
    print(f"\n{n_ok}/{len(report.checks)} checks passed")
    print(f"Report: {report_path(config, report.snapshot)}")

    if report.publishable:
        print("QUALITY GATE: PASSED (warehouse publication allowed)")
        return 0
    print(f"QUALITY GATE: FAILED -> {report.failed_checks}")
    print("Warehouse publication is BLOCKED.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
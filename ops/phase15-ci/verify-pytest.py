"""Execute pytest and fail CI if any required PostgreSQL case is skipped."""

import glob
import re
import subprocess
import sys


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in {"postgres", "all"}:
        raise SystemExit("Usage: verify-pytest.py postgres|all (run from backend)")
    postgres = sys.argv[1] == "postgres"
    targets = sorted(glob.glob("tests/test_phase*_postgresql.py") + glob.glob("tests/test_postgresql_*.py")) if postgres else ["tests"]
    if postgres and len(targets) != 9:
        raise SystemExit(f"Expected 9 PostgreSQL test modules, found {len(targets)}")
    collect = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", *targets], capture_output=True, text=True, check=False)
    match = re.search(r"(\d+) tests? collected", collect.stdout)
    if collect.returncode or not match:
        print(collect.stdout[-5000:], file=sys.stderr)
        print(collect.stderr[-5000:], file=sys.stderr)
        raise SystemExit("Pytest collection failed")
    collected = int(match.group(1))
    if postgres and collected != 36:
        raise SystemExit(f"Expected all 36 PostgreSQL cases, collected {collected}")
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-rs", *targets], check=False, capture_output=True, text=True)
    print(run.stdout, end="")
    print(run.stderr, end="", file=sys.stderr)
    summaries = re.findall(r"(?m)^([^\n]+) in [\d.]+s(?: \([^\n]+\))?$", run.stdout)
    summary = summaries[-1] if summaries else ""
    passed = int(re.search(r"(\d+) passed", summary).group(1)) if re.search(r"(\d+) passed", summary) else 0
    skipped = int(re.search(r"(\d+) skipped", summary).group(1)) if re.search(r"(\d+) skipped", summary) else 0
    failed = int(re.search(r"(\d+) failed", summary).group(1)) if re.search(r"(\d+) failed", summary) else 0
    print(f"GATE collected={collected} passed={passed} failed={failed} skipped={skipped} exit={run.returncode}")
    if run.returncode != 0 or skipped or failed or passed != collected:
        raise SystemExit("Required pytest cases did not all execute and pass")


if __name__ == "__main__":
    main()

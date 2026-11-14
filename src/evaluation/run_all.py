"""Compute evaluation tables and figures without generating report documents."""

import csv
import hashlib
import json
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import sys
import unittest


def run():
    status_path = Path("results/evaluation/overall_status.json")
    status_path.parent.mkdir(parents=True, exist_ok=True)
    status = dict(
        status="running", started_at=datetime.now(timezone.utc).isoformat(), completed_steps=[]
    )
    status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
    try:
        _run(status)
    except Exception as exc:
        status.update(status="failed", error=str(exc))
        status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
        raise
    status["completed_at"] = datetime.now(timezone.utc).isoformat()
    status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
    print(json.dumps(status, indent=2))
    return status


def _run(status):
    if not Path("data/raw/Online_Retail.csv").is_file():
        raise FileNotFoundError(
            "Put the team CSV at data/raw/Online_Retail.csv, then run from the project root."
        )
    os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")
    for name in ["clustering", "team_audit", "course_metrics"]:
        subprocess.run([sys.executable, "-m", "src.evaluation." + name], check=True)
        status["completed_steps"].append(name)

    base = Path("results/evaluation")
    audit = base / "team_audit"
    audit.mkdir(parents=True, exist_ok=True)
    suite = unittest.defaultTestLoader.discover("tests", pattern="test_evaluation*.py")
    with (audit / "evaluation_tests.log").open("w", encoding="utf-8") as stream:
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    tests = dict(
        tests=result.testsRun,
        passed=result.wasSuccessful() and result.testsRun > 0,
        failures=len(result.failures),
        errors=len(result.errors),
    )
    (audit / "test_results.json").write_text(json.dumps(tests, indent=2), encoding="utf-8")
    status["evaluation_tests"] = tests
    if not tests["passed"]:
        raise RuntimeError(
            "Evaluation tests failed or no tests were found; inspect evaluation_tests.log"
        )

    clustering = json.loads((base / "evaluation_status.json").read_text(encoding="utf-8"))
    association = json.loads((audit / "status.json").read_text(encoding="utf-8"))
    course = json.loads((base / "course_metrics/status.json").read_text(encoding="utf-8"))
    status.update(
        clustering=clustering["status"],
        association_and_integrated=association["status"],
        course_metrics=dict(
            status=course["status"],
            selected_sse_matches=course["selected_sse_matches"],
            reference_rules=course["reference_rules"],
        ),
    )
    if any(part["status"] != "passed" for part in (clustering, association, course)):
        raise RuntimeError("An evaluation stage did not pass; inspect the stage status files")

    selection = json.loads(
        Path("results/metrics/clustering_selection.json").read_text(encoding="utf-8")
    )
    provenance = []
    for name, expected in selection["input_sha256"].items():
        path = Path(name)
        # Private intermediate source files are omitted from the handoff package.
        if not path.is_file():
            continue
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        provenance.append(
            dict(
                file=name,
                expected_sha256=expected,
                actual_sha256=actual,
                matches=actual == expected,
            )
        )
    with (audit / "selection_hash_provenance.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(
            stream, fieldnames=["file", "expected_sha256", "actual_sha256", "matches"]
        )
        writer.writeheader()
        writer.writerows(provenance)
    warnings = [row["file"] for row in provenance if not row["matches"]]
    status.update(
        provenance_warnings=warnings,
        status="verified_with_provenance_warnings" if warnings else "verified",
    )


if __name__ == "__main__":
    run()

"""Check final run status independently of report generation and ZIP utilities."""

import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from src.evaluation.run_all import run


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.previous = Path.cwd()
        self.temp = tempfile.TemporaryDirectory()
        os.chdir(self.temp.name)

    def tearDown(self):
        os.chdir(self.previous)
        self.temp.cleanup()

    def fixture(self, *, mismatch=False, course_status="passed"):
        files = {
            "results/evaluation/evaluation_status.json": {"status": "passed"},
            "results/evaluation/team_audit/status.json": {"status": "passed"},
            "results/evaluation/course_metrics/status.json": {
                "status": course_status,
                "selected_sse_matches": True,
                "reference_rules": 1,
            },
        }
        Path("data/raw").mkdir(parents=True)
        Path("data/raw/Online_Retail.csv").write_text("unit-test fixture", encoding="utf-8")
        Path("results/metrics").mkdir(parents=True)
        artifact = Path("results/metrics/unit_test_artifact.csv")
        artifact.write_bytes(b"unit-test artifact")
        expected = hashlib.sha256(artifact.read_bytes()).hexdigest()
        files["results/metrics/clustering_selection.json"] = {
            "input_sha256": {
                artifact.as_posix(): "mismatched-fixture-hash" if mismatch else expected
            }
        }
        for name, value in files.items():
            path = Path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value), encoding="utf-8")

    def complete(self):
        suite = unittest.TestSuite([unittest.FunctionTestCase(lambda: None)])
        with (
            patch("src.evaluation.run_all.subprocess.run"),
            patch("src.evaluation.run_all.unittest.defaultTestLoader.discover", return_value=suite),
            patch("sys.stdout", new_callable=io.StringIO),
        ):
            return run()

    def test_failed_run_replaces_previous_success(self):
        status = Path("results/evaluation/overall_status.json")
        status.parent.mkdir(parents=True)
        status.write_text('{"status":"verified"}', encoding="utf-8")
        with self.assertRaises(FileNotFoundError):
            run()
        self.assertEqual(json.loads(status.read_text())["status"], "failed")

    def test_success_completes_without_report_generator(self):
        self.fixture()
        status = self.complete()
        self.assertEqual(status["status"], "verified")
        self.assertTrue(status["evaluation_tests"]["passed"])
        self.assertIn("completed_at", status)
        self.assertFalse(Path("reports").exists())

    def test_provenance_mismatch_remains_a_warning(self):
        self.fixture(mismatch=True)
        status = self.complete()
        self.assertEqual(status["status"], "verified_with_provenance_warnings")
        self.assertEqual(status["provenance_warnings"], ["results/metrics/unit_test_artifact.csv"])
        self.assertTrue(
            Path("results/evaluation/team_audit/selection_hash_provenance.csv").is_file()
        )

    def test_unbundled_source_intermediate_is_not_a_hash_mismatch(self):
        self.fixture()
        path = Path("results/metrics/clustering_selection.json")
        selection = json.loads(path.read_text())
        selection["input_sha256"]["data/processed/unbundled_fixture.csv"] = (
            "unavailable-source-hash"
        )
        path.write_text(json.dumps(selection), encoding="utf-8")
        status = self.complete()
        self.assertEqual(status["status"], "verified")
        self.assertEqual(status["provenance_warnings"], [])

    def test_empty_suite_cannot_finish_as_verified(self):
        self.fixture()
        with (
            patch("src.evaluation.run_all.subprocess.run"),
            patch(
                "src.evaluation.run_all.unittest.defaultTestLoader.discover",
                return_value=unittest.TestSuite(),
            ),
        ):
            with self.assertRaises(RuntimeError):
                run()
        status = json.loads(Path("results/evaluation/overall_status.json").read_text())
        self.assertEqual(status["status"], "failed")
        self.assertFalse(status["evaluation_tests"]["passed"])

    def test_unsuccessful_stage_cannot_finish_as_verified(self):
        self.fixture(course_status="mismatch")
        with self.assertRaises(RuntimeError):
            self.complete()
        status = json.loads(Path("results/evaluation/overall_status.json").read_text())
        self.assertEqual(status["status"], "failed")


if __name__ == "__main__":
    unittest.main()

"""Tests for TraceLite.

A test is a tiny program that checks your code gives the right answer.
Run them all with:

    python -m unittest discover -s tests -v
"""

import contextlib
import io
import os
import subprocess
import sys
import sqlite3
import tempfile
import unittest

# Make `import tracelite` work when running this file directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tracelite as tl  # noqa: E402
from tracelite.tracker import _percentile  # noqa: E402


def _rows(path, sql):
    """Run a query and close the connection (Windows locks open files)."""
    conn = sqlite3.connect(path)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


class TestEstimateCost(unittest.TestCase):
    """The money math must be correct -- this is the heart of the tool."""

    def test_known_model_one_million_tokens(self):
        # gpt-4o-mini is priced (0.15 in, 0.60 out) per 1M tokens.
        self.assertAlmostEqual(
            tl.estimate_cost("gpt-4o-mini", 1_000_000, 1_000_000), 0.75
        )

    def test_unknown_model_is_free(self):
        self.assertEqual(
            tl.estimate_cost("a-model-we-do-not-know", 1_000_000, 1_000_000), 0.0
        )

    def test_zero_tokens_cost_nothing(self):
        self.assertEqual(tl.estimate_cost("gpt-4o-mini", 0, 0), 0.0)


class TestPercentile(unittest.TestCase):
    """The p50 / p95 numbers in the report must be right."""

    def test_empty_list(self):
        self.assertEqual(_percentile([], 50), 0.0)

    def test_single_value(self):
        self.assertEqual(_percentile([10], 95), 10)

    def test_middle_of_two(self):
        self.assertEqual(_percentile([0, 10], 50), 5.0)  # halfway between 0 and 10

    def test_middle_of_four(self):
        self.assertEqual(_percentile([1, 2, 3, 4], 50), 2.5)  # between 2 and 3


class TestTrack(unittest.TestCase):
    """One AI call should produce exactly one saved row."""

    def test_records_a_successful_call(self):
        with tempfile.TemporaryDirectory() as folder:
            db = os.path.join(folder, "test.db")
            tl.init(db)
            with tl.track("gpt-4o-mini", provider="test", prompt="hi") as span:
                span.set_response("hello", prompt_tokens=1_000_000, completion_tokens=0)

            rows = _rows(db, "SELECT model, cost_usd, status FROM traces")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][0], "gpt-4o-mini")
            self.assertAlmostEqual(rows[0][1], 0.15)
            self.assertEqual(rows[0][2], "ok")

    def test_records_a_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            db = os.path.join(folder, "test.db")
            tl.init(db)
            with self.assertRaises(ValueError):
                with tl.track("gpt-4o-mini", provider="test", prompt="boom"):
                    raise ValueError("model returned 500")

            rows = _rows(db, "SELECT status, error FROM traces")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][0], "error")
            self.assertIn("ValueError", rows[0][1])


class TestArchive(unittest.TestCase):
    """A new run must archive the old rows and start with an empty database."""

    def setUp(self):
        from tracelite import tracker

        self.tracker = tracker
        self._old_cwd = os.getcwd()
        self._old_archive_dir = tracker.ARCHIVE_DIR
        self._tmp = tempfile.TemporaryDirectory()
        os.chdir(self._tmp.name)
        tracker.ARCHIVE_DIR = "archive"  # relative to the temp folder

    def tearDown(self):
        self.tracker.ARCHIVE_DIR = self._old_archive_dir
        os.chdir(self._old_cwd)
        self._tmp.cleanup()

    def _count(self, path):
        conn = sqlite3.connect(path)
        try:
            return conn.execute("SELECT COUNT(*) FROM traces").fetchone()[0]
        finally:
            conn.close()

    def test_archive_moves_old_rows_and_starts_clean(self):
        tl.init("traces.db")
        with tl.track("gpt-4o-mini", provider="test", prompt="first") as span:
            span.set_response("one", 0, 0)
        self.assertEqual(self._count("traces.db"), 1)

        tl.init("traces.db", archive=True)

        self.assertEqual(self._count("traces.db"), 0)  # this run starts fresh

        archived = os.listdir("archive")
        self.assertEqual(len(archived), 1)              # old data is kept
        self.assertEqual(self._count(os.path.join("archive", archived[0])), 1)

    def test_init_without_archive_keeps_rows(self):
        tl.init("traces.db")
        with tl.track("gpt-4o-mini", provider="test", prompt="first") as span:
            span.set_response("one", 0, 0)

        tl.init("traces.db")                            # no archive flag

        self.assertEqual(self._count("traces.db"), 1)
        self.assertFalse(os.path.isdir("archive"))


class TestEmptyState(unittest.TestCase):
    """A missing database must give a friendly message, never a traceback."""

    def test_report_without_a_database(self):
        from tracelite import tracker

        with tempfile.TemporaryDirectory() as folder:
            old = tracker._DB_PATH
            tracker._DB_PATH = os.path.join(folder, "missing.db")
            try:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    tl.report()
                self.assertIn("No traces yet", buf.getvalue())
                self.assertFalse(os.path.exists(tracker._DB_PATH))
            finally:
                tracker._DB_PATH = old

    def test_dashboard_returns_empty_result_without_a_database(self):
        from tracelite import dashboard

        with tempfile.TemporaryDirectory() as folder:
            old = dashboard.DB_PATH
            dashboard.DB_PATH = os.path.join(folder, "missing.db")
            try:
                result = dashboard.collect_traces()
                self.assertEqual(result["count"], 0)
                self.assertEqual(result["errors"], 0)
                self.assertEqual(result["traces"], [])
            finally:
                dashboard.DB_PATH = old


class TestDiff(unittest.TestCase):
    """The regression check must compare answers and fail politely."""

    def test_identical_text_scores_one(self):
        from tracelite import diff

        self.assertEqual(diff.similarity("same words", "same words"), 1.0)

    def test_unrelated_text_scores_low(self):
        from tracelite import diff

        self.assertLess(
            diff.similarity("the lead is hot", "completely unrelated answer"), 0.6
        )

    def test_missing_testcases_is_reported_not_raised(self):
        from tracelite import diff

        old_cwd = os.getcwd()
        old_cases = diff.TESTCASES
        with tempfile.TemporaryDirectory() as folder:
            os.chdir(folder)
            diff.TESTCASES = "testcases.json"
            try:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    diff.run()
                self.assertIn("Could not find testcases.json", buf.getvalue())
            finally:
                diff.TESTCASES = old_cases
                os.chdir(old_cwd)


class TestEnvironmentDatabase(unittest.TestCase):
    """TRACELITE_DB must work for the library and for a fresh CLI process."""

    def test_init_without_path_uses_env(self):
        from tracelite import tracker

        with tempfile.TemporaryDirectory() as folder:
            db = os.path.join(folder, "custom.db")
            old_env = os.environ.get("TRACELITE_DB")
            old_path = tracker._DB_PATH
            os.environ["TRACELITE_DB"] = db
            try:
                self.assertEqual(tracker.init(), db)
                self.assertEqual(tracker._DB_PATH, db)
                self.assertTrue(os.path.exists(db))
            finally:
                if old_env is None:
                    os.environ.pop("TRACELITE_DB", None)
                else:
                    os.environ["TRACELITE_DB"] = old_env
                tracker._DB_PATH = old_path

    def test_report_honours_env_in_a_fresh_process(self):
        with tempfile.TemporaryDirectory() as folder:
            db = os.path.join(folder, "custom.db")
            project = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            env = os.environ.copy()
            env["TRACELITE_DB"] = db
            env["PYTHONPATH"] = project + os.pathsep + env.get("PYTHONPATH", "")

            setup = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import tracelite as tl\n"
                    "tl.init()\n"
                    "with tl.track('gpt-4o-mini') as span:\n"
                    "    span.set_response('ok', 10, 5)\n",
                ],
                cwd=folder,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(setup.returncode, 0, setup.stderr)

            result = subprocess.run(
                [sys.executable, "-m", "tracelite.cli", "report"],
                cwd=folder,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertRegex(result.stdout, r"calls\s*:\s*1")


if __name__ == "__main__":
    unittest.main()

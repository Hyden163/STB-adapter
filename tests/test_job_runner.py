import subprocess
import sys
import threading
import time
import unittest

import job_runner


class JobRunnerTests(unittest.TestCase):
    def tearDown(self):
        job_runner.stop_current()

    def test_run_cmd_ok(self):
        out = job_runner.run_cmd([sys.executable, "-c", "print('hi')"], mode="test")
        self.assertIn("hi", out)
        self.assertIsNone(job_runner.current_proc())

    def test_stop_kills_long_job(self):
        errors = []

        def worker():
            try:
                job_runner.run_cmd(
                    [sys.executable, "-c", "import time; time.sleep(30)"],
                    mode="test",
                )
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        t = threading.Thread(target=worker)
        t.start()
        deadline = time.time() + 5
        while job_runner.current_proc() is None and time.time() < deadline:
            time.sleep(0.05)
        self.assertIsNotNone(job_runner.current_proc())
        result = job_runner.stop_current()
        self.assertTrue(result["ok"])
        t.join(timeout=5)
        self.assertFalse(t.is_alive())
        self.assertTrue(errors)
        self.assertIsInstance(errors[0], job_runner.JobStopped)

    def test_stop_when_idle(self):
        result = job_runner.stop_current()
        self.assertTrue(result["ok"])
        self.assertIn("没有", result.get("message", ""))


if __name__ == "__main__":
    unittest.main()

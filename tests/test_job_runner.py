import os
import sys
import tempfile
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

    def test_stop_kills_process_group(self):
        """Parent spawns a grandchild sleeper; stop must kill the whole group."""
        with tempfile.TemporaryDirectory() as tmp:
            pid_path = os.path.join(tmp, "grandchild.pid")
            # Parent starts grandchild that writes its pid then sleeps.
            grandchild = (
                "import os,time;"
                f"open({pid_path!r},'w').write(str(os.getpid()));"
                "time.sleep(30)"
            )
            parent = (
                "import subprocess,sys,time;"
                f"subprocess.Popen([sys.executable,'-c',{grandchild!r}]);"
                "time.sleep(30)"
            )
            errors = []

            def worker():
                try:
                    job_runner.run_cmd([sys.executable, "-c", parent], mode="test")
                except Exception as exc:  # noqa: BLE001
                    errors.append(exc)

            t = threading.Thread(target=worker)
            t.start()
            deadline = time.time() + 5
            while job_runner.current_proc() is None and time.time() < deadline:
                time.sleep(0.05)
            self.assertIsNotNone(job_runner.current_proc())

            deadline = time.time() + 3
            while time.time() < deadline and not os.path.exists(pid_path):
                time.sleep(0.05)
            self.assertTrue(os.path.exists(pid_path), "grandchild pid file missing")
            with open(pid_path, encoding="utf-8") as f:
                grandchild_pid = int(f.read().strip())
            os.kill(grandchild_pid, 0)  # alive before stop

            result = job_runner.stop_current()
            self.assertTrue(result["ok"])
            t.join(timeout=5)
            self.assertFalse(t.is_alive())
            self.assertTrue(errors)
            self.assertIsInstance(errors[0], job_runner.JobStopped)

            time.sleep(0.3)
            with self.assertRaises(ProcessLookupError):
                os.kill(grandchild_pid, 0)


if __name__ == "__main__":
    unittest.main()

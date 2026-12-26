"""Exercise the actual worker protocol without requiring Blender."""

import json
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from bricklib_core.orchestration.cancellation import (
    CancellationToken,
    TaskCancelledError,
    task_cancellation_context,
)
from bricklib_rendering.errors import RenderBackendError
from bricklib_rendering_pyrender import cycles_worker

_DRIVER = """
import json, os, sys, time
from pathlib import Path
assert sys.argv[1:] == ["--worker"]
for line in sys.stdin:
    directory, samples, device = json.loads(line)
    root = Path(directory)
    (root / "started").touch()
    if samples == -1:
        sys.exit("test crash")
    if samples == -2:
        time.sleep(20)
    if samples != 0:
        (root / "image.png").write_text(json.dumps([os.getpid(), samples, device]))
    (root / "complete").touch()
"""


class CyclesWorkerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.worker = cycles_worker.CyclesWorker()
        self.addCleanup(self.worker.close)

    def render(self, name, samples, device="CPU"):
        directory = Path(self.temp.name) / name
        directory.mkdir()
        self.worker.render(
            [sys.executable, "-c", _DRIVER], device, directory, samples, device
        )
        return json.loads((directory / "image.png").read_text())

    def test_serializes_independent_jobs_and_restarts_on_device_change(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [pool.submit(self.render, f"job {n} é", n) for n in (16, 64, 256)]
            results = [job.result() for job in jobs]
        pid = results[0][0]
        self.assertEqual(results, [[pid, n, "CPU"] for n in (16, 64, 256)])
        process = self.worker._child.process
        self.assertNotEqual(self.render("other", 16, "METAL")[0], pid)
        self.assertIsNotNone(process.poll())
        self.worker.close()
        self.assertIsNone(self.worker._child)

    def test_crash_and_missing_output_do_not_poison_next_job(self):
        with self.assertRaisesRegex(RenderBackendError, "test crash"):
            self.render("crash", -1)
        with self.assertRaisesRegex(RenderBackendError, "Cycles render failed"):
            self.render("missing", 0)
        self.assertEqual(self.render("next", 16)[1], 16)

    def test_cancel_active_job_kills_child_and_waiting_cancel_leaves_it_alone(self):
        active = CancellationToken()

        def run():
            with task_cancellation_context(active):
                self.render("slow", -2)

        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(run)
            try:
                started = Path(self.temp.name) / "slow" / "started"
                deadline = time.monotonic() + 5
                while not started.exists():
                    self.assertLess(time.monotonic(), deadline)
                    time.sleep(0.01)
                proc = self.worker._child.process
                waiting = CancellationToken()
                waiting.cancel()
                with task_cancellation_context(waiting):
                    with self.assertRaises(TaskCancelledError):
                        self.render("waiting", 16)
                self.assertIsNone(proc.poll())
            finally:
                active.cancel()
            with self.assertRaises(TaskCancelledError):
                future.result(timeout=3)
        self.assertIsNotNone(proc.poll())
        self.assertEqual(self.render("retry", 64)[1], 64)

    def test_timeout_and_idle_cleanup(self):
        with patch.object(cycles_worker, "_JOB_SECONDS", 0.1):
            with self.assertRaisesRegex(RenderBackendError, "timed out"):
                self.render("timeout", -2)
        with patch.object(cycles_worker, "_IDLE_SECONDS", 0.1):
            self.render("idle", 16)
            child = self.worker._child
            child.process.wait(timeout=5)
            self.worker.close()
            self.assertFalse(Path(child.work.name).exists())

"""Remote execution and wire conformance."""

import dataclasses
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

from bricklib_core.orchestration.cancellation import (
    CancellationToken,
    TaskCancelledError,
)
from bricklib_execution.config import OrchestrationConfig
from bricklib_execution.model import TaskDeferred, TaskProgress, TaskSpec, TaskSucceeded
from bricklib_execution.remote import RemoteScheduler
from bricklib_execution.wire import decode_result, encode_result
from bricklib_worker.main import post


class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.scheduler = RemoteScheduler(
            OrchestrationConfig.default(), ("127.0.0.1", 0)
        )
        self.url = "http://127.0.0.1:" + str(self.scheduler.listener.server_port)
        self.addCleanup(self.scheduler.shutdown)

    def test_deferred_round_trip(self):
        original = TaskDeferred((TaskSpec("frames"),), TaskSpec("encode"))
        self.assertEqual(decode_result(encode_result(original)), original)

    def test_assignment_progress_and_expiry(self):
        with ThreadPoolExecutor(1) as pool:
            for cancel in (False, True):
                seen = []
                token = CancellationToken()
                task = TaskSpec("frames", required_capabilities=("video-frame-render",))
                future = pool.submit(self.scheduler.run, task, seen.append, token)
                identity = {"pool": "video", "worker": "encoder", "pid": 12}
                self.assertEqual(post(self.url + "/claim", identity), {})
                for _ in range(50):
                    lease = post(self.url + "/claim", {**identity, "pool": "render"})
                    if lease:
                        break
                    time.sleep(0.01)
                body = {"lease": lease["lease"]}
                if cancel:
                    token.cancel()
                    with self.assertRaises(TaskCancelledError):
                        future.result(2)
                else:
                    progress = TaskProgress("frame", "Rendering", 1, 2)
                    post(
                        self.url + "/progress",
                        {**body, "progress": dataclasses.asdict(progress)},
                    )
                    post(
                        self.url + "/finish",
                        {**body, "result": encode_result(TaskSucceeded({"ok": True}))},
                    )
                    self.assertEqual(future.result(2), {"ok": True})
                    self.assertEqual(seen, [progress])
                self.assertTrue(post(self.url + "/heartbeat", body)["cancel"])

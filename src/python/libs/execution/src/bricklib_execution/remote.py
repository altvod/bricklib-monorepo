"""Single-server in-memory task scheduler for a private Compose network."""

import dataclasses
import json
import logging
import queue
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from bricklib_execution.model import TaskExecutionError, TaskProgress, TaskSpec
from bricklib_execution.observer import TaskWorkerAssignment
from bricklib_execution.orchestrator import compatible_pool_ids
from bricklib_execution.scheduler import Scheduler
from bricklib_execution.wire import decode_result


@dataclasses.dataclass
class _Job:
    task: TaskSpec
    pools: tuple[str, ...]
    events: queue.Queue = dataclasses.field(default_factory=queue.Queue)
    pool: str | None = None
    worker: str | None = None
    seen: float = dataclasses.field(default_factory=time.monotonic)


class RemoteScheduler(Scheduler):
    """Lease attempts to polling workers and reject late results by lease ID."""

    def __init__(self, config, address):
        self._config = config
        self._lock = threading.Lock()
        self._jobs: dict[str, _Job] = {}
        self._pool_contact: dict[str, float] = {}
        self._runtimes = {}
        self._closed = threading.Event()
        self.listener = ThreadingHTTPServer(address, _Handler)
        self.listener.exchange = self.exchange
        threading.Thread(target=self.listener.serve_forever, daemon=True).start()

    def shutdown(self):
        self._closed.set()
        self.listener.shutdown()
        self.listener.server_close()

    def available_runtimes(self, capabilities):
        pools = compatible_pool_ids(self._config, capabilities)
        with self._lock:
            return set().union(*self._recent_runtimes(pools))

    def _recent_runtimes(self, pools):
        now = time.monotonic()
        return [
            runtimes
            for (pool, _), (seen, runtimes) in self._runtimes.items()
            if pool in pools and now - seen < 30
        ]

    def exchange(self, path, body):
        with self._lock:
            if path == "/claim":
                pool = body["pool"]
                runtimes = set(body.get("runtimes", ()))
                self._runtimes[pool, body["worker"]] = time.monotonic(), runtimes
                for key, job in self._jobs.items():
                    if (
                        job.pool is None
                        and pool in job.pools
                        and runtimes.issuperset(job.task.required_runtimes)
                    ):
                        job.pool = pool
                        job.worker = body["worker"]
                        job.seen = time.monotonic()
                        job.events.put(
                            TaskWorkerAssignment(pool, body["worker"], body["pid"])
                        )
                        return {"lease": key, "task": dataclasses.asdict(job.task)}
                return {}
            job = self._jobs.get(body["lease"])
            if not job or job.pool is None:
                return {"cancel": True}
            if path == "/finish":
                job.events.put(decode_result(body["result"]))
            elif path == "/progress":
                job.events.put(TaskProgress(**body["progress"]))
            elif path != "/heartbeat":
                raise ValueError("Unknown worker endpoint")
            job.seen = time.monotonic()
            self._pool_contact[job.pool] = job.seen
            key = job.pool, job.worker
            if key in self._runtimes:
                self._runtimes[key] = job.seen, self._runtimes[key][1]
            return {"cancel": False}

    def _run_once(
        self,
        task,
        progress_callback,
        cancellation_token,
        observer,
        attempt,
        max_attempts,
    ):
        pools = compatible_pool_ids(self._config, task.required_capabilities)
        if not pools:
            raise TaskExecutionError(f"No compatible pool for {task.task_type}")
        lease = uuid.uuid4().hex
        job = _Job(task, pools)
        deadline = None
        with self._lock:
            self._jobs[lease] = job
        try:
            while not self._closed.is_set():
                if cancellation_token:
                    cancellation_token.raise_if_cancelled()
                now = time.monotonic()
                # Healthy pools can be busy for minutes on earlier frame ranges.
                with self._lock:
                    if job.pool is None:
                        last = max(
                            job.seen,
                            *(self._pool_contact.get(pool, 0) for pool in pools),
                        )
                        expired = now - last > 90
                        if task.required_runtimes and now - job.seen > 3:
                            recent = self._recent_runtimes(pools)
                            if recent and not any(
                                r.issuperset(task.required_runtimes) for r in recent
                            ):
                                raise TaskExecutionError(
                                    "No compatible worker advertises "
                                    + ", ".join(task.required_runtimes)
                                )
                    else:
                        expired = now - job.seen > 30
                if expired:
                    description = task.label or task.task_type
                    logging.getLogger(__name__).warning(
                        "Lease expired for %s in %s, worker %s, attempt %d/%d",
                        description,
                        job.pool or pools,
                        job.worker,
                        attempt,
                        max_attempts,
                    )
                    if job.pool is not None:
                        raise TaskExecutionError(
                            f"Lost heartbeat from {job.pool}/{job.worker} for "
                            f"{description} after 30s "
                            f"(attempt {attempt}/{max_attempts})"
                        )
                    raise TaskExecutionError(
                        f"No worker claimed {description} in pools {pools} for 90s"
                    )
                if deadline and now >= deadline:
                    raise TaskExecutionError(f"Task {task.task_type} exceeded timeout")
                try:
                    event = job.events.get(timeout=0.1)
                except queue.Empty:
                    continue
                if isinstance(event, TaskWorkerAssignment):
                    timeout = (
                        task.timeout_seconds
                        or self._config.pools[event.pool_id].task_timeout_seconds
                        or self._config.default_task_timeout_seconds
                    )
                    if timeout:
                        deadline = now + timeout
                    if observer:
                        observer.started(task, event, attempt, max_attempts)
                elif isinstance(event, TaskProgress):
                    if progress_callback:
                        progress_callback(event)
                    if observer:
                        observer.progress(task, event)
                else:
                    return event
            raise TaskExecutionError("Scheduler stopped")
        finally:
            with self._lock:
                self._jobs.pop(lease, None)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        try:
            length = int(self.headers["Content-Length"])
            if not 0 < length <= 64 * 1024 * 1024:
                raise ValueError("Invalid request length")
            response = self.server.exchange(
                self.path, json.loads(self.rfile.read(length))
            )
            data = json.dumps(response).encode()
        except ValueError, TypeError, KeyError:
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

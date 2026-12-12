"""One process per container. All graphics calls stay on the main thread."""

import argparse
import dataclasses
import json
import os
import socket
import threading
import time
from urllib.request import Request, urlopen

from bricklib_execution.local import execute_worker_task
from bricklib_execution.model import TaskSpec
from bricklib_execution.wire import encode_result
from bricklib_tasks import worker_tasks  # noqa: F401 - register handlers


def post(url, body):
    request = Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=10) as response:
        return json.load(response)


def execute(url, claim):
    stop = threading.Event()
    cancelled = threading.Event()

    def send(path, **values):
        if post(url + path, {"lease": claim["lease"], **values})["cancel"]:
            cancelled.set()

    def heartbeat():
        while not stop.wait(1):
            try:
                send("/heartbeat")
            except OSError:
                cancelled.set()
                return

    watcher = threading.Thread(target=heartbeat, daemon=True)
    watcher.start()
    try:
        result = execute_worker_task(
            TaskSpec(**claim["task"]),
            lambda p: send("/progress", progress=dataclasses.asdict(p)),
            cancelled,
        )
        send("/finish", result=encode_result(result))
    finally:
        stop.set()
        watcher.join()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scheduler", default="http://server:8766")
    parser.add_argument("--pool", required=True)
    parser.add_argument("--max-tasks", type=int, default=50)
    args = parser.parse_args()
    identity = {"pool": args.pool, "worker": socket.gethostname(), "pid": os.getpid()}
    completed = 0
    while completed < args.max_tasks:
        try:
            claim = post(args.scheduler + "/claim", identity)
            if claim:
                execute(args.scheduler, claim)
                completed += 1
            else:
                time.sleep(0.25)
        except OSError as exc:
            print(f"Scheduler connection failed: {exc}", flush=True)
            time.sleep(2)

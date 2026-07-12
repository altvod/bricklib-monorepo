from __future__ import annotations

import os
import time
from pathlib import Path

from bricklib.orchestration.cancellation import raise_if_cancelled
from bricklib.orchestration.model import (
    TaskDeferred,
    TaskProgress,
    TaskSpec,
    TaskSucceeded,
)
from bricklib.orchestration.progress import report_task_progress
from bricklib.orchestration.registry import register_task_handler


@register_task_handler("test.echo")
def echo(task: TaskSpec) -> TaskSucceeded:
    """
    Return the submitted payload for worker orchestration tests.
    """
    return TaskSucceeded({"value": task.payload["value"]})


@register_task_handler("test.defer")
def defer(_task: TaskSpec) -> TaskDeferred:
    """
    Defer execution to one child task, then resume.
    """
    return TaskDeferred(
        children=(
            TaskSpec(
                task_type="test.echo",
                payload={"value": "child"},
                required_capabilities=("basic",),
            ),
        ),
        resume_task=TaskSpec(
            task_type="test.resume",
            payload={"prefix": "parent:"},
            required_capabilities=("basic",),
        ),
    )


@register_task_handler("test.resume")
def resume(task: TaskSpec) -> TaskSucceeded:
    """
    Combine child task output with the resume payload.
    """
    child_results = task.payload["child_results"]
    return TaskSucceeded({"value": task.payload["prefix"] + child_results[0]["value"]})


@register_task_handler("test.env")
def environment(task: TaskSpec) -> TaskSucceeded:
    """
    Return one environment variable from the worker process.
    """
    return TaskSucceeded({"value": os.environ.get(str(task.payload["name"]))})


@register_task_handler("test.sleep")
def sleep(task: TaskSpec) -> TaskSucceeded:
    """
    Sleep for a requested duration and return the submitted value.
    """
    time.sleep(float(task.payload["seconds"]))
    return TaskSucceeded({"value": task.payload["value"]})


@register_task_handler("test.progress")
def progress(task: TaskSpec) -> TaskSucceeded:
    """Report deterministic task progress before succeeding."""
    report_task_progress(
        TaskProgress(
            stage_id="work",
            stage_label="Working",
            stage_completed=int(task.payload["completed"]),
            stage_total=int(task.payload["total"]),
        )
    )
    return TaskSucceeded({"value": task.payload["value"]})


@register_task_handler("test.fail-once")
def fail_once(task: TaskSpec) -> TaskSucceeded:
    """Fail once using a file marker, then succeed on retry."""
    marker = Path(os.fspath(task.payload["marker"]))
    if not marker.exists():
        marker.write_text("failed", encoding="utf-8")
        raise RuntimeError("first attempt failed")
    return TaskSucceeded({"value": "retried"})


@register_task_handler("test.crash")
def crash(_task: TaskSpec) -> TaskSucceeded:
    """
    Write deterministic native-style stderr output, then exit the worker.
    """
    os.write(2, b"worker crash marker\\n")
    os._exit(17)


@register_task_handler("test.wait-for-cancel")
def wait_for_cancel(_task: TaskSpec) -> TaskSucceeded:
    """
    Run until the orchestration cancellation context is signalled.
    """
    while True:
        raise_if_cancelled()
        time.sleep(0.01)

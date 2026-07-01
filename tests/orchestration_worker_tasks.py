from __future__ import annotations

import os
import time

from bricklib.orchestration.cancellation import raise_if_cancelled
from bricklib.orchestration.model import TaskDeferred, TaskSpec, TaskSucceeded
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

"""JSON representation shared by the private task listener and workers."""

from dataclasses import asdict

from bricklib_execution.model import (
    TaskDeferred,
    TaskFailed,
    TaskResult,
    TaskSpec,
    TaskSucceeded,
)


def encode_result(result: TaskResult) -> dict:
    return {"kind": type(result).__name__, "data": asdict(result)}


def decode_result(message: dict) -> TaskResult:
    data = message["data"]
    match message["kind"]:
        case "TaskSucceeded":
            return TaskSucceeded(**data)
        case "TaskFailed":
            return TaskFailed(**data)
        case "TaskDeferred":
            return TaskDeferred(
                tuple(TaskSpec(**child) for child in data["children"]),
                TaskSpec(**data["resume_task"]),
            )
        case _:
            raise ValueError("Unknown task result")

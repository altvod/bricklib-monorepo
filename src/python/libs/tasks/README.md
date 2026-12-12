# bricklib-tasks

Define task types, required capabilities and handlers. Loading worker_tasks registers handlers. Payloads must work through JSON as well as native process queues.

[Implementation](src/bricklib_tasks) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_video_worker_tasks.py)

## Direct workspace dependencies

[application](../../libs/application/README.md), [core](../../libs/core/README.md), [documents](../../libs/documents/README.md), [execution](../../libs/execution/README.md), [rendering](../../libs/rendering/README.md), [video](../../libs/video/README.md), [workspace](../../libs/workspace/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_video_worker_tasks.py
```

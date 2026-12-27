# bricklib-worker

Start via just docker-up. brickworker takes `--pool assembly`, `--pool render` or `--pool video` and a private --scheduler URL. Keep OpenGL work on the main thread.

[Implementation](src/bricklib_worker) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_remote.py)

## Direct workspace dependencies

[execution](../../libs/execution/README.md), [tasks](../../libs/tasks/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_remote.py
```

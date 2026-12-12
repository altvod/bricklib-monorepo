# bricklib-execution

Schedule capability-based work, track progress and cancellation, and manage native processes or HTTP leases. Keep domain handlers outside this package.

[Implementation](src/bricklib_execution) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_orchestration.py)

## Direct workspace dependencies

[core](../../libs/core/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_orchestration.py
```

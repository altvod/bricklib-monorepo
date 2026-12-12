# bricklib-rendering

Define scenes, framing, environments, renderer interfaces and output requests without importing a concrete graphics backend.

[Implementation](src/bricklib_rendering) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_rendering_interface.py)

## Direct workspace dependencies

[core](../../libs/core/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_rendering_interface.py
```

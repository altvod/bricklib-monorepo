# bricklib-core

Identifiers, quantities, geometry, formula text, model values and cooperative cancellation. Keep runtime calculations independent of project loading.

[Implementation](src/bricklib_core) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_geometry.py)

## Direct workspace dependencies

None

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_geometry.py
```

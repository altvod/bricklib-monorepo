# bricklib-assembly

Manage resolved brick instances, placements, occupancy, rigid subassemblies and enactments. The geometry processor operates on resolved values.

[Implementation](src/bricklib_assembly) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_assembly_geometry_processor.py)

## Direct workspace dependencies

[core](../../libs/core/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_assembly_geometry_processor.py
```

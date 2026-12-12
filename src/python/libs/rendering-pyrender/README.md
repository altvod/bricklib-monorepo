# bricklib-rendering-pyrender

Load 3MF models and render scenes with trimesh, pyrender and OpenGL. Run just test-render and just test-integration after graphics changes.

[Implementation](src/bricklib_rendering_pyrender) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_trimesh_pyrender_backend.py)

## Direct workspace dependencies

[core](../../libs/core/README.md), [rendering](../../libs/rendering/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_trimesh_pyrender_backend.py
```

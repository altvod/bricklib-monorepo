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

The optional Cycles still adapter shares the resolved mesh scene, runs a
private Blender subprocess per rendering process and returns a PNG per view.
The subprocess starts on demand and exits after two idle minutes. Blender is not
a Python workspace dependency. See [still render profiles](../../../../docs/public/reference/rendering.md#still-render-profiles)
for installation and device settings.

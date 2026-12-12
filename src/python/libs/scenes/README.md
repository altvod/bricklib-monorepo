# bricklib-scenes

Convert placed assembly state into renderable scenes. This adapter connects assembly and rendering while keeping their models independent.

[Implementation](src/bricklib_scenes) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_assembly_render_scene.py)

## Direct workspace dependencies

[assembly](../../libs/assembly/README.md), [core](../../libs/core/README.md), [rendering](../../libs/rendering/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_assembly_render_scene.py
```

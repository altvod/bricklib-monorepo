# bricklib-application

Coordinate validation, compilation, rendering, draft previews and exports through a project-scoped BricklibApplication. CLI and HTTP share these use cases.

[Implementation](src/bricklib_application) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_application.py)

## Direct workspace dependencies

[assembly](../../libs/assembly/README.md), [assets](../../libs/assets/README.md), [core](../../libs/core/README.md), [documents](../../libs/documents/README.md), [execution](../../libs/execution/README.md), [expressions](../../libs/expressions/README.md), [manuals](../../libs/manuals/README.md), [rendering](../../libs/rendering/README.md), [rendering-pyrender](../../libs/rendering-pyrender/README.md), [scenes](../../libs/scenes/README.md), [video](../../libs/video/README.md), [workspace](../../libs/workspace/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_application.py
```

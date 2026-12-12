# bricklib-workspace

Load projects, index references, resolve project-dependent inputs, edit source and run project-bound manual plans. Filesystem ownership stays here.

[Implementation](src/bricklib_workspace) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_project_workspace_editor.py)

## Direct workspace dependencies

[assembly](../../libs/assembly/README.md), [assets](../../libs/assets/README.md), [core](../../libs/core/README.md), [documents](../../libs/documents/README.md), [execution](../../libs/execution/README.md), [expressions](../../libs/expressions/README.md), [manuals](../../libs/manuals/README.md), [rendering](../../libs/rendering/README.md), [video](../../libs/video/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_project_workspace_editor.py
```

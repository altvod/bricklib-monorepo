# bricklib-cli

Run just cli project --help. Parse user arguments, build requests and report results. HTTP startup belongs to brickserver.

[Implementation](src/bricklib_cli) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_cli.py)

## Direct workspace dependencies

[application](../../libs/application/README.md), [assembly](../../libs/assembly/README.md), [assets](../../libs/assets/README.md), [core](../../libs/core/README.md), [documents](../../libs/documents/README.md), [execution](../../libs/execution/README.md), [expressions](../../libs/expressions/README.md), [rendering](../../libs/rendering/README.md), [rendering-pyrender](../../libs/rendering-pyrender/README.md), [workspace](../../libs/workspace/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_cli.py
```

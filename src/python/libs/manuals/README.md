# bricklib-manuals

Own BAMS grammar and syntax trees, step models, manual rendering and compiled bundle storage. Project-bound execution is integrated in workspace.

[Implementation](src/bricklib_manuals) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_manual_dsl_parser.py)

## Direct workspace dependencies

[assembly](../../libs/assembly/README.md), [assets](../../libs/assets/README.md), [core](../../libs/core/README.md), [expressions](../../libs/expressions/README.md), [rendering](../../libs/rendering/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_manual_dsl_parser.py
```

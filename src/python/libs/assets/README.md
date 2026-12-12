# bricklib-assets

Define reusable library assets, schema loading, typed references, catalogs and tags. Preserve source tracking across edits.

[Implementation](src/bricklib_assets) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_asset_dependencies.py)

## Direct workspace dependencies

[core](../../libs/core/README.md), [expressions](../../libs/expressions/README.md), [rendering](../../libs/rendering/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_asset_dependencies.py
```

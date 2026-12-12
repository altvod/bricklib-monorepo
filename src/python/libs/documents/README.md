# bricklib-documents

Resolve page layouts, paginate and export documents. Respect page formats, export profiles and manual image references.

[Implementation](src/bricklib_documents) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_document_generation.py)

## Direct workspace dependencies

[assets](../../libs/assets/README.md), [core](../../libs/core/README.md), [manuals](../../libs/manuals/README.md), [rendering](../../libs/rendering/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_document_generation.py
```

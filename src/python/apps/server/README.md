# bricklib-server

Start with just server. Expose one loaded project over HTTP, manage operations and schedule tasks. See the HTTP contract before changing requests.

[Implementation](src/bricklib_server) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_api_server.py)

## Direct workspace dependencies

[application](../../libs/application/README.md), [assets](../../libs/assets/README.md), [core](../../libs/core/README.md), [documents](../../libs/documents/README.md), [execution](../../libs/execution/README.md), [manuals](../../libs/manuals/README.md), [rendering](../../libs/rendering/README.md), [tasks](../../libs/tasks/README.md), [video](../../libs/video/README.md), [workspace](../../libs/workspace/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_api_server.py
```

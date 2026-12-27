# Artifacts

A compiled manual directory contains `manual-manifest.yaml` and referenced
step images. Keep image paths relative to their bundle. The manifest records
source and dependency information, compiler inputs and ordered steps. Reuse a
bundle only when the requested cache policy and freshness checks allow it.
The [manifest model](../../src/python/libs/manuals/src/bricklib_manuals/compilation/model.py)
and [store tests](../../tests/test_compiled_manual.py) define the current layout.

Worker results reference files in the shared cache. Clients receive the filename,
MIME type and a download URL once a file-export operation succeeds. Treat that
URL as temporary. Save the downloaded document or video outside the cache.
Use the CLI for multi-file document image exports.

## Rendering defaults

Compiled manual dependencies include the effective renderer engine and settings.
Recheck freshness before reusing a compiled manual in a document with a different renderer.

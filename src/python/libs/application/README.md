# bricklib-application

Coordinate validation, compilation, rendering, draft previews and exports through a project-scoped BricklibApplication. CLI and HTTP share these use cases.

[Implementation](src/bricklib_application) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_application.py)

## Direct workspace dependencies

[assembly](../../libs/assembly/README.md), [assets](../../libs/assets/README.md), [core](../../libs/core/README.md), [documents](../../libs/documents/README.md), [execution](../../libs/execution/README.md), [expressions](../../libs/expressions/README.md), [manuals](../../libs/manuals/README.md), [rendering](../../libs/rendering/README.md), [rendering-pyrender](../../libs/rendering-pyrender/README.md), [scenes](../../libs/scenes/README.md), [video](../../libs/video/README.md), [workspace](../../libs/workspace/README.md)

## Scattering

[Set composition creation](src/bricklib_application/set_composition.py)
expands the inventory and maps ordered poses to instances. It owns scene
selection, view generation and floor settings. The shared
[collision adapter](src/bricklib_application/collision_shapes.py) applies
model offsets and supplies shapes for both set compositions and arrangements.

[Scattering](src/bricklib_application/scattering) takes only shapes and a seed,
and returns poses in input order. Keep project, composition, preset and rendering
dependencies outside that package. Inject a `Scatterer` for alternative layouts.
The gravity implementation accepts a world factory so the seeded
drop policy is independent of the rigid body engine. Only the optional
adapter imports native physics. Collision proxies are boxes or convex hulls,
so openings cannot interlock accurately. The seed reproduces a drop for a
given inventory, model geometry and runtime. Persist poses for portability.

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_application.py
```

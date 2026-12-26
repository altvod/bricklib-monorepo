# Project workspace

Load [project.yaml](../../examples/basic/project/project.yaml) from the project root.
Each library entry supplies an ID and a path resolved relative to that directory.
Preserve sibling directories when copying a project. Missing required references
must be reported, including unresolved manual sources during execution.

An asset reference consists of owner (type and ID), kind and ID. A structural
parent such as a set describes placement. Existing operations take the reference
and let the backend locate storage. Source filenames and directory names may differ
from IDs. Preserve identity on path changes. For ID changes update references
in assets and configuration, including parser spans in formulas and BAMS.

Keep `project.yaml`, `cli.yaml` and `orchestration.yaml` separate from editable
assets. Manuals, documents, styles, formats, sets, videos and profiles are assets.
See [directory formats](../../docs/public/reference/project-configuration.md)
and the [workspace schema](../../src/python/libs/workspace/src/bricklib_workspace/project/project_schema.py).

## Library models

Optional `libraries[].model_directories` entries resolve under that library root.
For a nonempty list, project validation and geometry edits check resolved paths
against those directories and require existing 3MF files. Unreferenced files
are valid. `geometry_id_pattern` is an optional regular expression with at least
one capture group. It affects suggestions only. See [model directories](../../docs/public/reference/project-configuration.md#model-directories).

A library's optional [materialized brick ID settings](../../docs/public/reference/project-configuration.md#materialized-brick-ids)
control suggestions for new materializations. Existing references and IDs are unchanged.

## Distance literals

The optional `project.yaml` key `policies.distance_literals` accepts
`unrestricted` (default) or `variables-only`. Reject unknown values. In
`variables-only` mode, reject parsed length literals anywhere in library
formulas outside variable definitions and in project and set BAMS formulas.
Check before variable expansion, including nested expressions and zero with
units. Unitless zero is valid. Project validation and staged edits share this
rule. See [policy tests](../../tests/test_distance_policy.py).

## Compositions

Floor position applies across all views when the scene preset enables a floor.
Set `floor_position` to `bounds` (default) or `geometry` to subtract the
preset offset from the lowest visible bounding box or mesh vertex respectively.
Use `floor_position: fixed` with `floor_z_mm: 0` for a pile resting at world
Z = 0. Only fixed positioning accepts a height and it ignores the preset offset.

Project and set `compositions/` directories share a project-wide ID namespace.
[CompositionSchema](../../src/python/libs/workspace/src/bricklib_workspace/serialization/schemas/composition.py)
validates source and structured edits. Index references to materialized bricks
and camera and scene presets in defaults and views. Manual export freezes the
placements at export time. Rendering depends only on the composition and its
referenced assets.

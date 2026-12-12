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

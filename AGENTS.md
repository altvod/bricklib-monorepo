# AGENTS.md

Guidelines for automated contributors working in this repository.

## Local Overrides

- If `AGENTS.local.md` exists at the repository root, load it in addition to this file.
- `AGENTS.local.md` contains machine-specific or user-specific instructions that should not be committed or published.
- Local instructions may override the rules in this file when they conflict.

## Project Habits

- Prefer small, focused changes that match the surrounding code style.
- Do not revert user changes or unrelated work in the tree.
- Run the project verification command appropriate for the current local setup.
- Keep documentation current when changing public behavior, config formats, DSL syntax, CLI commands, generated artifacts, or architecture.

## Python Design Preferences

- Use inheritance for polymorphism. Do not model polymorphic concepts as closed unions or tag-dispatch structures unless there is a strong, explicit reason.
- Prefer abstract base classes for extension points and implementation interfaces. Do not use protocols for project polymorphism unless there is a clear reason that inheritance is unsuitable.
- Prefer frozen dataclasses for DTOs and value objects. Use mutable state only when the domain genuinely needs it, such as `AssemblyState`.
- Add docstrings to new classes.
- Do not put logic in `__init__.py` files for any package or subpackage unless it is absolutely unavoidable.
- Avoid formula expressions in low-level assembly/runtime structures. Assembly geometry should operate on already-resolved values.
- Keep user-facing docs focused on observable syntax, commands, artifacts, and behavior. Put implementation details such as parser/interpreter/plan/processor/schema internals in architecture docs instead.

## Architecture Boundaries

- Keep subpackage domains separate. Avoid coupling user-configured
  asset-library definitions directly to runtime assembly, rendering, parser, or
  loader internals.
- Keep reusable definitions separate from context-specific request DTOs. For example, project presets should contain reusable style/configuration, while per-call choices such as target objects, framing, output size, or generated instance IDs should live in request/state objects.
- Prefer explicit transformation or adapter layers when data crosses package boundaries. For example, use an instantiator, resolver, evaluator, or converter rather than making one domain object know how another domain works.
- Keep DTOs focused on carrying data for one layer or boundary. Avoid mixing loaded external resources, user config, runtime state, and renderer-specific objects in the same model unless the design explicitly calls for that bridge.
- Keep the architecture docs updated with an overview of internal component boundaries and data flow when adding or reshaping major subsystems.

## Asset Library And Project Data

- User-defined item IDs should serialize as flat strings, not objects with nested `value` fields.
- Asset file names are storage locations, not asset identities. Asset IDs must
  be read from file content. Editors may use IDs to locate loaded DTOs and may
  use loaded source filenames to write back to disk, but must not infer IDs from
  file names. Matching filenames to IDs may be a validation convention, not a
  loading or identity rule.
- Reusable asset definitions belong in asset libraries where appropriate:
  cameras, lighting, scene presets, materials, brick geometries, and connection
  ports.
- Context-specific values, such as render output and framing target, should stay out of reusable project presets.

## Serialization

- Put marshmallow schemas in concrete modules inside `bricklib.serialization.schemas`.
- Expression serialization should support formula expressions only. Non-formula expressions should fail clearly.
- Use `snake_case` for Python identifiers, BAMS identifiers and functions, and
  configuration field names. Use `kebab-case` for serialized enum and tagged-type
  values containing multiple words; do not use underscores in serialized enum
  values.

## Parser

- The built-in formula parser uses Lark with LALR.
- Keep parser implementations self-contained in subpackages under `bricklib.evaluation.parser` so additional parsers can be plugged in later.
- Keep raw formula text in `bricklib.formula`; parsed formula nodes and unit resolution belong to `bricklib.evaluation`.
- Variable references in formulas use bracket syntax, for example `[block_size]`.

## Examples

- Example configs should prefer reusable definitions over duplicated variants.
- Brick geometry references connection ports by ID, with per-connection transformations for placement.
- Keep example formulas consistent with the documented parser syntax and include units where values are dimensional angles or lengths.

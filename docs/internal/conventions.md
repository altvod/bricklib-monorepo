# Domain and Python conventions

## Project Habits

- Prefer small, focused changes that match the surrounding code style.
- Do not revert user changes or unrelated work in the tree.
- Run the project verification command appropriate for the current local setup.
- Keep documentation current when changing public behavior, config formats, DSL syntax, CLI commands, generated artifacts, or architecture.
- When adding or changing user-facing asset settings, update the full Studio path in the same change: schemas/API detail data, source parsing, draft normalization, visual editor controls, serialization back to source, and tests. Public config settings and the UI editor must stay in sync.

## Opaque identifiers

This is a repository-wide invariant. It covers every user-owned identity,
including projects, libraries, assets, profiles, presets, sets, styles, models,
ports, variables, manuals, compositions, videos and their named elements.
It applies to production code in every language, including tools, defaults,
migrations, preview paths, caches and UI labels.

1. Never embed a user-defined ID in code. Constants, default arguments,
   lookup tables, templates, placeholder references and fallbacks count.
2. Never branch on an ID's spelling or prefer a named asset, even conditionally.
   No prefix, suffix, case, substring, regular expression, filename or example
   project convention conveys a role. Never build one existing asset's ID from
   another. A reference such as a buffer scene must be declared or inherited.
3. Resolve roles through explicit user configuration, a declared relationship
   or a user selection. Preserve explicit choices. Report missing references
   with their field paths. Never replace a broken selection silently. Document
   inheritance and any order-based fallback for an unconfigured operation.
4. Represent absence explicitly, including in cache keys. Never use a possible
   user ID as a sentinel. Keep runtime objects anonymous, isolate their namespace
   or allocate IDs verified free in the entire relevant scope.
5. Index configuration references and rewrite them on explicit ID changes.
   Keep UI, worker and CLI resolution consistent within their declared scopes.

Equality against a supplied identity, qualified reference syntax, search and
sorting are valid. A naming suggestion for a *new* object cannot identify an
existing dependency. Fixed schema keys, asset kinds, documented language tokens,
protocol identifiers and private runtime handles in isolated namespaces belong
to the implementation. Concrete asset IDs belong in user data, example files,
documentation examples and test fixtures.

**Review requirement.** Run `just architecture` for Python and Studio syntax
checks. Review indirect lookups and dynamic values manually. Test with unrelated
IDs, misleading names and renamed references. Verify that only the names change.
For new defaults test absent configuration and explicitly missing references.

## Terminology and naming consistency

- During design, implementation and review, check related operations, public
  contracts, code, documentation and UI labels before choosing names.
- Reuse the same nouns and verbs for the same concepts and operations. Follow
  the family's patterns for modifiers, word order, number and argument names.
  Adapt casing and punctuation to each language or interface.
- Reserve distinct terms for meaningful differences in behavior or role.
  Explanatory prose can describe an effect without adding another command name.
- If a suggested name conflicts with established usage, point it out and
  recommend the consistent alternative. If existing usage varies, explain
  which term you recommend and why. Respect deliberate terminology changes
  and account for compatibility before changing public names.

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
- Use separate unresolved/config DTOs and resolved/runtime DTOs when user-facing
  configuration needs context to become renderer input. For example, scene
  presets own reusable floor/shadow structure, manual styles may override
  environment colors, and render requests receive fully resolved
  `RenderEnvironment` values.
- Keep the architecture docs updated with an overview of internal component boundaries and data flow when adding or reshaping major subsystems.

## Asset Library And Project Data

- User-defined item IDs should serialize as flat strings, not objects with nested `value` fields.
- Asset file names are storage locations, not asset identities. Asset IDs must
  be read from file content. Editors may use IDs to locate loaded DTOs and may
  use loaded source filenames to write back to disk, but must not infer IDs from
  file names. Matching filenames to IDs may be a validation convention, not a
  loading or identity rule.
- Directory names for directory-backed assets are also storage locations, not
  asset identities. Source path editors may rename either a file or a directory,
  depending on the asset storage model, without implying an ID change.
- Project-level and library-level assets are same-class editable assets. Use
  `AssetRef(owner, kind, id)` as the shared identity model for both; the owner
  is the namespace (`ProjectRef` or `LibraryRef`), while `structural_parent`
  describes placement inside project/library structure.
- Existing asset operations should take `AssetRef` as their identity input and
  derive structural context on the backend. Do not require the UI or client code
  to pass derived context such as set IDs, library paths, source paths, or
  structural parent IDs unless the operation is explicitly editing those values.
- Asset metadata editing should be capability-driven. Backends should expose
  capabilities such as source path rename, asset ID rename, and tags; frontends
  should prefer those capabilities over asset-type special cases.
- Ordinary asset source updates must parse through the schema or parser for the
  specific asset type and must not change the asset ID. Use explicit asset ID
  change machinery for renames, and return affected assets/files from that
  operation for UI refresh and review.
- Asset update APIs should accept staged update maps rather than ordered action
  lists. Process requested actions in canonical order: source, path, then ID.
  Source updates include structured visual-editor edits and tag edits; tags are
  not a separate update action. Explicit ID updates are the only legal way to
  change asset identity.
- BAMS manual source updates must parse successfully, preserve the declared
  manual ID, and use explicit ID-change machinery for manual ID changes. BAMS
  manuals do not support editable asset tags unless an explicit metadata syntax
  is added for them.
- Reference rewrites should use parser source spans where available. Formula
  and BAMS references should not be updated with broad string replacement.
- Project assets such as manuals, sets, documents, manual styles, page formats,
  and export profiles must use the asset editing API, not config-file editing.
  Reserve config-file editing for `cli.yaml` and `studio.yaml`. Keep startup
  files `project.yaml` and `orchestration.yaml` outside the editing API.
- Config files are not assets, but references inside config files should still
  be extracted at load time and participate in asset ID rewrites.
- Reusable asset definitions belong in asset libraries where appropriate:
  cameras, lighting, scene presets, materials, brick geometries, and connection
  ports.
- Context-specific values, such as render output and framing target, should stay out of reusable project presets.

## Serialization

- Put marshmallow schemas in concrete modules inside the owning library’s serialization modules.
- Expression serialization should support formula expressions only. Non-formula expressions should fail clearly.
- Use `snake_case` for Python identifiers, BAMS identifiers and functions, and
  configuration field names. Use `kebab-case` for serialized enum and tagged-type
  values containing multiple words; do not use underscores in serialized enum
  values.

## Parser

- The built-in formula parser uses Lark with LALR.
- Keep parser implementations self-contained in subpackages under `bricklib_expressions.evaluation.parser` so additional parsers can be plugged in later.
- Keep raw formula text in `bricklib_core.formula`; parsed formula nodes and unit resolution belong to `bricklib_expressions.evaluation`.
- Variable references in formulas use bracket syntax, for example `[block_size]`.

## Examples

- Example configs should prefer reusable definitions over duplicated variants.
- Brick geometry references connection ports by ID, with per-connection transformations for placement.
- Keep example formulas consistent with the documented parser syntax and include units where values are dimensional angles or lengths.

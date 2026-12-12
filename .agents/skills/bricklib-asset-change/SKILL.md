---
name: bricklib-asset-change
description: Carry a Bricklib asset format or metadata change through source loading, workspace editing, HTTP details and Studio controls. Use for new asset settings, reference handling or identity changes.
---

Read contracts/asset-library/README.md, contracts/api/README.md and docs/internal/architecture/ui-source-editing.md from the repository root.
Trace the field from its owning schema to its runtime converter. Keep formulas in definitions and resolve them before assembly.

Exercise both raw and structured source. Verify the API detail dump, Studio draft normalization, controls, serialization and save/reload.
Preserve unknown storage names and derive placement from AssetRef. Stage source, path and ID edits in that order. Only explicit ID changes may rewrite indexed references. Check diagnostics on an invalid draft and a no-op round trip on a valid draft.

Use a temporary copy of examples/basic for write tests. Run just verify. For visible changes, exercise the affected editor in Studio.

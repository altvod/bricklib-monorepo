# UI Source Editing

The Studio UI edits asset source through backend validation. Source-backed edits
must preserve the same parsing semantics as the project loaders and asset
schemas.

## YAML Source Edits

YAML source semantics belong in backend code or a real YAML parser. UI code must
not infer YAML meaning from indentation-sensitive line scans when the result is
used to update source content.

The asset metadata tag editor uses backend-owned YAML source replacement. Tags
remain a source edit: the backend generates updated source text, validates it
through the normal asset editing pipeline, and the regular save path persists
the source update.

## Structured Editors

Studio structured editors operate on JSON draft data. When a visual edit needs
to update source text, the UI sends schema-shaped detail data to the backend.
Editable asset detail data is produced from Marshmallow schema dumps, including
one-of `type` discriminator values. The backend converts detail data to
source-format DTOs, owns YAML emission, validates the result through the normal
editable asset adapter, and returns updated source text plus schema-shaped
detail data.

Detail payloads must not use generic Python dataclass labels as type values.
Polymorphic values exposed through Studio APIs use the same finite `type` enum
values as the relevant Marshmallow one-of schema.

The browser must not parse YAML source text or build YAML source text for visual
editors. Raw source edits remain text edits and are validated by the backend
before save/check operations.

## BAMS drafts

The manual editor uses a cursor over the original BAMS. The parser retains a concrete tree
with offsets mapped through separator normalization. ManualSource applies edits at those
offsets. The semantic interpreter also exposes the final scope of a prefix so the editor
can map instance handles to accessible expressions, including named steps, sequences and
subassembly-local bindings. Copies with no binding are visible but unavailable for selection.

The application assembles the prefix, tracks connection observations before the cursor
and exposes available endpoints. A proposed command generates a new source string and
evaluates it in isolation. For earlier edits, it executes the remaining steps as well.
Bounded cursor caches are keyed by application, registry identity, source, cursor, style
and set. Studio rejects superseded responses and keeps confirmed source snapshots for
undo and redo. Save still uses the normal staged asset updates.

The render task accepts a batch of views of one cursor. A worker caches the project and
model geometry by dependency fingerprint. Each batch owns a GL session, applies scene
deltas between views and adds temporary arrow meshes after camera fitting. An optional
segmentation pass encodes instance and port hits for that frame. These meshes and camera
choices never enter compiled manuals. Disconnected requests use cooperative cancellation.

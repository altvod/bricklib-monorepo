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
to update source text, the UI sends schema-shaped draft data to the backend. The
backend owns YAML emission, validates the result through the normal editable
asset adapter, and returns updated source text plus structured detail data.

The browser must not parse YAML source text or build YAML source text for visual
editors. Raw source edits remain text edits and are validated by the backend
before save/check operations.

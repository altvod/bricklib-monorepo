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

## Known Follow-Up Areas

Several structured editors still read or rewrite YAML with UI-side line scans or
simple YAML-subset parsing. They should be migrated to backend-parsed DTOs,
backend source-update operations, or a real YAML AST strategy before they are
relied on for syntax-preserving edits across arbitrary valid YAML.

Known affected editor families include:

- material
- variable
- document export profile
- transform template
- brick geometry
- materialized brick
- connection primitive
- connection port
- camera preset
- lighting preset
- scene preset
- page format
- manual style and document editors that use the UI simple YAML parser

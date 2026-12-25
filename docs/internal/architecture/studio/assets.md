# Assets and references

[Studio guide](index.md) · [Asset contract](../../../../contracts/asset-library/README.md)
· [Drag helpers](../../../../src/typescript/apps/studio/src/structure.js)

## Identity travels with the representation

Use `AssetRef(owner, kind, id)`. Placement and filenames can change. A manual
under a set still has an asset identity. A linked library owns its reusable
definitions. Configuration files use a separate reference. An item in the Assets
browser is not necessarily draggable.

| Surface | Primary interaction | Secondary interaction |
| --- | --- | --- |
| Structure asset node | Open the asset | Drag, or right-click for creation and copying |
| Structure category | Expand or collapse | Right-click for compatible creation |
| Assets card | Open the item | Hover or focus for details, drag an asset |
| Metadata reference or usage with asset identity | Open referenced item | Drag into compatible destinations |
| Editable reference | Choose with pencil or accept a drop | Open the resolved target, clear where optional |
| Workspace tab | Activate the item | Close or open tab context menu |
| Manual wizard tile | Select a candidate in the current action | Inspect availability and selection feedback |

Keep selection, expansion and activation distinct. A wizard choice can represent a
placed instance or a set allocation. Only expose asset dragging where a real asset
reference is available. Preserve the current filter and destination draft during drag.

## Assets pane filters

Keep item type and refresh in the fixed heading. Owner, tags and type-specific
controls scroll inside a disclosure. Chips remain outside the disclosure.
[Filter controls](../../../../src/typescript/apps/studio/src/asset-filters.js)
derive membership, port and materialization lookups from the complete saved
browser catalog on load and refresh. Apply all restrictions locally. Use the
geometry's qualified reference to look up ports for either brick type. Set
membership follows direct inventory dependencies. Hidden criteria are dormant
until their type returns. Clear resets all refinements while keeping the type.

## Drag protocol

Use `setupAssetDragSource`. The payload includes the canonical asset reference,
type and ID, plus optional display metadata. The drag advertises copy. Keep the
in-memory payload for browsers that restrict data access during dragover. Clear
it on dragend. Plain text alone does not establish a valid internal asset drag.

Use `setupAssetDropTarget` for simple assignments. Declare accepted kinds and
apply additional eligibility checks where needed. Repeat the check on drop.
An accepted child field consumes the event before a parent can insert a row.
Resolve authority and structure on the backend, irrespective of display metadata.

## Reuse has several meanings

- **Assign** stores a reference. Editing the referenced asset later can change
  behaviour. Unresolved references retain the user's value for diagnosis.
- **Insert a template** copies steps into the local sequence. Keep formulas and
  order. The sequence has no live link to that template.
- **Copy settings** accepts another asset of the same kind, excludes the destination
  itself and offers a selection dialog. Keep the target identity. The target accepts
  a click, Enter, Space or a drop. See [settings copy](../../../../src/typescript/apps/studio/src/editor/inspector.js).
- **Duplicate a row** copies current draft values. Generate a distinct local name or
  alias where applicable. See [lists](interactions.md).
- **Copy an asset** proposes an independent source and ID in Structure. Validate the
  destination and explain which contents are included. Never infer identity from storage.

For a new reference field use [renderEditableAssetReference](../../../../src/typescript/apps/studio/src/editor/controls.js).
Supply its expected type, value and update callback. Offer clear only if absence
is legal. Keep a picker available for users who cannot drag. Check how a field
behaves when nested inside a row that accepts the same asset type.

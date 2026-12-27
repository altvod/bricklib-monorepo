# Ordered lists, Add areas and drops

[Studio guide](index.md) · [Asset drags](assets.md) · [Transformation example](../../../../src/typescript/apps/studio/src/controls.js)

## Anatomy

```text
Section heading
  ── insert before item 1 ────────────────────────────
  [handle] [type or summary] [parameters] [remove]
           [optional expanded editor]
  ── insert before item 2 ────────────────────────────
  [handle] [type or summary] [parameters] [remove]
  ┌─────────────────────────────────────────────────┐
  │ Add Identity   Add Translation   Add Rotation    │
  └─────────────────────────────────────────────────┘
                  Entire append target
```

Keep the Add area present for zero, one and many items. Match its width, edge
spacing and alignment to the rows. A gap before a row is an insertion target.
The final area intentionally has a different operation. Show accepted feedback on
the whole area, including over a button or its SVG. Keep nested fields usable.

## Choose a concrete type

A homogeneous list has one domain action such as **Add brick**. A polymorphic list
offers one labelled button per supported variant. Put its semantic icon before the
label, group choices together and let them wrap. Initialize the chosen subtype
immediately. A type selector on a row may reset subtype-specific fields. Keep
irreversible losses clear before switching.

| List | Choices | External asset accepted by list | Internal scope |
| --- | --- | --- | --- |
| Transformation | Identity, translation, rotation | Transform template | Same sequence in same tab |
| Geometry connections | Connection port | Connection port | Same geometry |
| Provided and accepted placements | Primitive | Connection primitive | Both placement lists in one port |
| Stash | Brick | Geometry or materialized brick matching the stash type | Append copies |
| Set inventory | Brick | Materialized brick | Same set |
| Lighting preset | Ambient, directional, point | None | Same preset |
| Document sections | Manual, gallery, layered page, set inventory | None | Same document |
| Layered page | Text, image | None | Same section |
| Video clips | Manual, composition, hold | None | Same video |
| Port enactments | Enactment | None | Same port |

“None” describes the outer list. A row can still contain an asset picker. Other
collections such as video overlays can have their own Add and ordering buttons.
Check for a handle before offering instructions about dragging.

## Apply one operation

| Source | Gap | Final Add area | Row or field |
| --- | --- | --- | --- |
| Existing row handle | Move before the target | Append a deep copy | Geometry connection rows choose before/after by pointer half |
| Compatible asset | Insert a populated row | Append a populated row | A reference sets its value. A connection row can insert next to it. |
| Transform template | Insert all steps in order | Append all steps | Replace one step when dropped directly on it |
| Invalid type or foreign internal scope | Reject | Reject | Leave the draft unchanged |

1. Distinguish an asset payload from an internal row. Scope the latter to the
   destination tab and relevant list. A nested transformation must not reorder its parent.
2. Advertise `move`, `copy` or rejection during dragover. Accepted targets cancel
   the browser default. Clear highlights on true leave, drop, cancellation and end.
3. On drop, read the current draft. Guard indices and adjust a forward insertion
   after removal. Moving before oneself or immediately after oneself changes nothing.
4. Deep-copy nested parameters when duplicating. Keep the original in place.
   Apply the list's naming rules, including collision-safe aliases or `-copy` suffixes.
5. Apply one structured edit. An asynchronous template load must use the current
   steps at completion so that recent field edits survive.

[Clip and enactment lists](../../../../src/typescript/apps/studio/src/append-list.js)
share a local helper. It accepts a list, append target and updater that supplies
the latest editable items. Their handles also copy on activation and move with
arrow keys. More specialised lists have separate handlers for typed asset drops
and replacement. [Regression checks](../../../../tests/test_studio_preview_guards.py)
cover spacing, internal copy and use of current drafts.

**Gaps.** Several older lists rely on dragging for reordering. The final Add area
cannot also serve as an unambiguous end-of-list move target. Offer explicit
move controls where end placement matters. Preserve keyboard access as lists evolve.

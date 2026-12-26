# Controls, icons and hints

[Studio guide](index.md) · [Shared buttons](../../../../src/typescript/apps/studio/src/preview-controls.js)
· [Hint implementation](../../../../src/typescript/apps/studio/src/hints.ts)

## Choose controls by meaning

| Need | Pattern |
| --- | --- |
| Main command | Use the common action button with an icon and short verb. Group related actions in a stable order. |
| Viewport navigation | Use the [shared view gizmo](previews.md#view-gizmo) with transparent, borderless icon buttons and hover and focus hints. |
| Repeated row action | Compact icon button with an accessible name specific to the row action. |
| Destructive action | Use the danger treatment and a verb describing what will be removed. Confirm significant losses. |
| Binary setting | Labelled checkbox for explicit settings, pressed state for a toggle in a toolbar. |
| Cycle through a small set | Show current state, name the next state in the hint. Use a selector when direct choice matters. |
| Disclosure | Expose expanded state, keep the heading visible and preserve the user's position. |
| Choice of subtype | Use [polymorphic Add buttons](interactions.md) for creation and a selector for an existing value. |
| Reference | Use the [typed picker and drop field](assets.md), with open and optional clear actions. |
| Numeric value | Pair the unit with the field. Apply range and step constraints where the schema defines them. |
| Formula | Preserve the expression, units, variables and literal zero. Never coerce it through a numeric input. |
| Color | Pair a swatch with an editable value. Retain alpha where supported. |
| Optional setting | Make absence explicit. Distinguish inherited, zero, false and empty values. |

Use labels that stay visible after typing. Group related axes and values together.
Keep icons aligned to the corresponding field, including when a neighbouring row
expands. Reuse shared controls across representations of the same domain object.

## Icon vocabulary

![All Studio icon glyphs with their sprite names](icons.svg)

The [sprite](../../../../src/typescript/apps/studio/src/icons.svg) is embedded by Vite.
Use [createIcon](../../../../src/typescript/apps/studio/src/icons.ts) with the name
shown above, without the `icon-` prefix. The SVG is decorative and unfocusable.
Its containing button owns the name. Use the existing mapping for asset types,
light and camera variants, transformation steps and operation status. Keep stroke
and color consistent with the surrounding theme.

- Asset icons identify **what** a card, tab or link represents.
- Action icons identify **what happens**. A pencil edits, open-in-tab follows a
  reference, a grip manipulates a row, a trash can removes it.
- A state icon can show **what is selected**. The mode or shape hint names what a
  click changes. Always pair status color with words, shape or another signal.

## Hints are part of the control

Give every action an accessible name and a discoverable explanation. The name
identifies the control. Use a hint to clarify scope, side effects, unavailable
conditions, alternative gestures or shortcuts. Keep essential validation and
destructive consequences visible without hover.

| Control | Useful hint |
| --- | --- |
| Check | Validate selected changes without writing files. |
| Refresh | Preview the current draft once without saving or changing refresh mode. |
| Drag handle | Drag between rows to move. Drop on Add to duplicate. |
| Unavailable isolate action | Select a placed brick to enable isolation. |
| Shape button | Preview shape: Sphere. Switch to dodecahedron. |

For a new action set `button.dataset.hint` near its handler. Use `aria-label` for
an icon-only control even if the hint is present. The delegated hint appears on
focus or after a short hover, stays inside the window and dismisses on Escape,
scroll or removal. It uses text content, preserves existing descriptions and
does not intercept clicks. Gizmos supply their own hover/focus labels. Asset cards
have a separate details popup. Avoid simultaneous hint mechanisms.

**Gaps.** Some specialised buttons still rely on native titles or short labels.
Disabled native controls can be skipped during keyboard navigation. Provide a visible
reason nearby, or use a focusable `aria-disabled` action with activation blocked
where its explanation is essential. Older picker and drag interactions need further
keyboard coverage.

## Visual review

Use the tokens in [base.css](../../../../src/typescript/apps/studio/src/styles/base.css).
Check light, dark and autumn themes, long values, tight panes, zoom and keyboard
focus. Distinguish hover, focus, selected, disabled, busy and destructive states.
Avoid fixed-width rows that conceal actions. Keep a single obvious scrolling surface
per pane and constrain dialogs to the viewport.

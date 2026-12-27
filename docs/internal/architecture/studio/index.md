# Studio UI architecture and design guide

Start with the [illustrated workspace reference](../../../public/reference/studio.md)
for visible behaviour and the [guided manual exercise](../../../public/guides/studio.md)
for an end-to-end example. This guide describes the decisions behind those interactions.
It applies to Studio contributions, including new editors and small controls.

## Choose a starting point

| Design question | Reference |
| --- | --- |
| Where should this feature open? | [Shell, navigation and layout](layout.md) |
| What does clicking or dragging an asset mean? | [Assets and references](assets.md) |
| How do users add, move, replace and copy items? | [Lists and drops](interactions.md) |
| Which button, field, icon or hint should I use? | [Controls and icon catalogue](controls.md) |
| Which preview controls and refresh policy fit? | [Previews and viewports](previews.md) |
| Which state changes, survives switching or reaches disk? | [Drafts and persistence](editing.md) |
| What should users see while waiting or recovering? | [Feedback and operations](feedback.md) |
| Which editors already solve this problem? | [Editor catalogue](editor-catalog.md) |

## Principles

1. **Keep browsing available during editing.** Let the user find a dependency on
   the left while the destination stays open on the right.
2. **Preserve identity across representations.** A tree asset, browser card and
   reference can all open the same item. Use owner, kind and declared ID.
3. **Reuse the interaction for the concept.** A rotation has the same inputs and
   drop rules in a geometry offset, port placement or template.
4. **Show the consequence before commitment.** Distinguish assign, insert, copy,
   replace and move. Make destructive actions explicit. Offer a picker or controls
   alongside drag interactions.
5. **Reveal complexity as needed.** Keep a summary and primary action visible.
   Expand parameters in place. Preserve surrounding context and scroll.
6. **Keep viewing independent of authoring.** A view reset, sample shape change or
   refresh cannot modify a source draft. Preview generation can be expensive.
   Provide one-shot refresh alongside a reversible automatic mode.
7. **Protect unfinished work.** Run each edit against the latest draft. Keep edits
   local until save and show which files an identity change would affect.

The tables describe shipped behaviour. Instructions to contributors define the
expected design for new work. **Gaps** identify differences that still need attention.
Do not infer behaviour solely from a shared CSS class.

## Preset references

Follow the [opaque identifier rules](../../conventions.md#opaque-identifiers).
Use reference pickers and stored configuration for defaults. Display inheritance
without materializing it in the draft. Changing a default must preserve any
explicit selection and invalidate affected preview state.

## Review a change

- Identify its shell location, state owner, accepted inputs, empty and unavailable states.
- Check keyboard focus, hints, icons, contrast, overflow and the no-drag path.
- Exercise initial load, consecutive edits, manual refresh, changing refresh mode
  during a delay, tab switches, stale responses, invalid input and recovery.
- Compare visual and source drafts. For persistence changes check save and reload
  in an isolated example. Keep the [source contract](../ui-source-editing.md) intact.
- Update the catalogue, relevant pattern and public example together. Add a
  browser interaction or focused regression test.

Run `just test-studio` and `just verify` from the repository root. Run
`just test-browser` against a running example with Chrome. For alternate ports use
`STUDIO_URL=http://127.0.0.1:18765 just test-browser`. To deliberately recapture
the screenshots with the bundled example use `STUDIO_REFERENCE_IMAGES=1 just test-browser`.
Review the images before committing. Regenerate the icon sheet with
`node src/typescript/apps/studio/tests/icon-catalog.mjs`.

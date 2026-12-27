# Drafts and persistence

[Studio guide](index.md) · [Source editing contract](../ui-source-editing.md)
· [Workspace storage](../../../../src/typescript/apps/studio/src/browser.js)

## State owners

| Scope | Examples | Lifetime |
| --- | --- | --- |
| Browser preference | Theme, preview dimensions, controls, Steps auto-refresh | Local storage |
| Navigation | Rail selection, filter values and tree expansion | Remembered by the browser |
| Workspace | Active tab ID, open item descriptors | Restored when compatible items can be opened |
| Asset tab | Primary view, preview mode, orientation, generated shape, dirty content, staged path and ID | Included in workspace serialization |
| Live companion | Render snapshot, editor Auto-refresh, port matches, pending timers | Open tab, subject to resets |
| Editor component | Selection, wizard state, expanded sections, scroll position | Defined by the owning editor |
| Temporary interaction | Pointer hover, hint, menu or active drag | Ends on dismissal, completion or teardown |
| Project files | Saved source, storage path, declared IDs | Persistent and shared with CLI and workers |

Treat browser state as recoverable convenience. A restored dirty draft is not proof
of a successful save. Avoid storing large renders or transient requests with tab
descriptors. Cancel timers and pending work when a tab closes.

**Ignore set quantities** belongs to the open manual tab. Keep it across
Editor reconstruction and undo/redo. Exclude it from saved workspace state,
source history and the set inventory. Refresh open inventory choices when
the setting changes and keep it fixed while reviewing a candidate.

**Calculator** keeps combinations and update mode in memory on the open
set tab. Its full-width primary view resolves the latest structured draft
and requests usage for selected manuals. Keep evaluated usage local to
that view. Only Apply counts stages a structured set edit. Preserve all
aliases and replacement quantities.

## Edit lifecycle

1. **Open.** Resolve by reference, activate an existing tab or create one. Load
   content, metadata and structured details. Do not accept source typing into a
   placeholder while the load is pending.
2. **Draft.** Source typing changes the local text. A visual change first updates
   a typed draft, including any previous pending edit. Send schema-shaped data to
   the backend for source generation. Update details and text together.
   Parse changed YAML on the server before entering Editor or Metadata and
   when restoring unsaved content. Retain the loaded details for Revert.
   Wait for the latest structured response before staging Check or Save.
3. **Order responses.** [Structured edits](../../../../src/typescript/apps/studio/src/editor/drafts.js)
   track both render sequence and source sequence. Ignore superseded results.
   Read live values before applying list operations, delayed callbacks or a second
   change to a compound field. Preserve false, zero and unset values distinctly.
4. **Inspect.** Mark preview inputs stale. The active preview policy decides when
   to render. [Preview state](previews.md) is independent of dirty state.
5. **Stage.** Group source (including tags), storage path and explicit ID changes.
   A source edit retains the declared ID. Let users review affected files and
   select changes where offered. Only `studio.yaml` and `cli.yaml` use the
   configuration editing API. Restore tabs only for those configuration kinds.
6. **Check or save.** Respect backend diagnostics and `can_save`. The backend applies
   source, path and ID in that order. On success refresh affected tabs, references,
   project data and affected previews. Reconcile any changed identity with the
   workspace tab key.
7. **Recover.** Revert from the loaded original. Reload from storage. Explain the
   difference when unsaved changes exist. Preserve work when validation fails.

The manual editor has an additional cursor, candidate and undo history. Its wizard
can preview a proposal before committing it to the draft. A manual step confirmation
is still a local edit. See [manual drafts](../ui-source-editing.md#bams-drafts).

When entering a Connect brick or port picker, select the first enabled tile.
A direct scene pick takes priority. For a new inventory brick, prefer the server's
`suggested_port` when present. Initialize only on forward navigation so Back and
redraws preserve explicit selection or deselection. Inventory in New, Connect and Allocate
previews the default brick. Confirm or Enter accepts the default. Activating any
brick tile advances immediately. Select the first visible
brick on entry and after search, order or quantity changes, with buffered instances
first. Keep the selection and filtered list together on Back.
Pin **Subassembly…** ahead of buffered and catalog bricks when both attachment
paths are available. Go directly to the group picker when only groups qualify.

For connection edits, use the cursor's mode and pending enactments to guide
the wizard. A motion started in the current step becomes due in the next.
Review **Continue all enactments** as one candidate and one undo operation.
Use `can_rotate_or_repeat` alongside the selected group's reference and lock.
Continuing each motion once can leave stages pending. Only enable Rotate and
Repeat in a continuation step after the last motion finishes.
The server replays later steps to check changes to the active set. Keep the
stricter ordering checks in the visual editor so Source can interleave
independent work and previews can show an unfinished motion.

## Regression example

Edit a field and immediately duplicate its row. Inspect the copied parameters,
switch to Source, edit a formula, return to Editor, check diagnostics, then refresh.
Confirm the last keystroke survives. On a disposable project also save, reload and
check storage identity and reference updates. Use the same path for a rejected
formula to verify recovery.

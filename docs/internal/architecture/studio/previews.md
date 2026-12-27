# Preview and viewport contract

[Studio guide](index.md) · [User controls](../../../public/reference/studio.md#choose-when-to-refresh)
· [Shared gizmo API](../../../../src/typescript/apps/studio/README.md#shared-3d-view-controls)

## Size the image frame

For a fixed output, give the available space to `.preview-fit` and place a
`.preview-frame` inside it. Set `--preview-ratio` to width divided by height
(square by default). The frame fits both axes as the pane resizes. Keep controls
on the outer stage and apply pan and zoom only to the image. For views with
different output sizes, use the displayed bitmap's dimensions while a draft is stale.

For an asset rendered to the available space, request the viewport's inner
dimensions through `previewDimensionsForElement`. Keep saved brick thumbnails
square so multiple panes can reuse one cached render.

## Decide who refreshes

| Surface | Refresh policy |
| --- | --- |
| Arrangement clips | Preview clip on demand, optional per-clip Auto-refresh and frame slider. Show stale results until refreshed. |
| Asset browser thumbnails | Queue saved representations as needed. Settings controls image refresh and caches. |
| [Materializations](../../../../src/typescript/apps/studio/src/editor/materializations.js) | Read the saved catalogue by geometry owner and ID. Refresh on creation and on request. Queue visible thumbnails independently of draft preview controls. |
| Local stash | Use the [shared companion tabs](layout.md#editor-layout-contract). Render the first nonempty layout, then mark edits stale until Refresh or Auto-refresh. Inventory updates locally and has no render toolbar. |
| Set editor and Inventory | Show entries in draft order. Update aliases and quantities locally. Queue visible thumbnails of saved materialized bricks using the browser cache and dimensions. |
| Renderer preset | Render the draft once on opening or changing subjects or scenes. Default Auto-refresh to the engine’s automatic policy for its current settings. Use a labeled navigation preview for expensive drafts. |
| [Ports](../../../../src/typescript/apps/studio/src/editor/port-arrows.js) | `port-arrows` uses draft geometry and the shared preview pose. Visibility, highlighting, labels and opacity composite locally. The `ports` workspace key still selects Matching bricks and retains independent match settings. |
| [Brick Profile](../../../../src/typescript/apps/studio/src/editor/brick-profile.js) | Use the asset draft snapshot with canonical pose. Layout and connection detail are local preferences. Profiles always have an opaque white background. Expand and PNG export await pending edits and use current source. |
| Rendered asset companion | Initial render, **Refresh** and **Auto-refresh** per open tab when available. |
| Document Pages | Same draft controls, plus a separate document cache action. |
| Manual Steps | Initial inspection, **Refresh** and a browser-wide **Auto-refresh** preference for manuals. |
| Interactive scene or gizmo | Respond directly to navigation, selection and camera actions. |
| Local swatch, variable value, page outline | Use their own local or resolved data. Avoid an inactive render switch. |
| Export | Explicit command using current source, followed in Operations. |

For an expensive draft-derived result, provide **both** a one-shot command and a
switch. Default to manual for new rendered tabs. Users often need several edits to
produce a valid formula or useful render. Keep manual refresh available even in
automatic mode. Never force a user to switch modes to obtain one result.

### State transitions

1. Wait for source before capturing a draft. Ordinary asset previews can start from
   the saved asset. Pages, Ports, Matching bricks and Profile capture an initial snapshot. A restored dirty
   draft can differ from a saved preview immediately.
2. Compare the latest source with the snapshot, or the loaded original when showing
   a saved asset. Include chosen matches and appearance in Matching bricks. Show **Stale**
   immediately, including while typing without a full editor redraw.
3. In manual mode keep the existing asset snapshot until refresh. Stale manual
   Steps hide index-based actions until inspection catches up. The visual manual
   editor and its scene keep working.
4. In automatic mode debounce edits. Studio currently waits 650 ms for editor
   previews and 700 ms for manual inspection. Enabling catches up. Disabling clears
   pending timers. A manual click cancels the queued duplicate. Already submitted
   work can finish.
5. Wait for pending structured source before refreshing. Capture content and
   preview-specific options together. Refresh the companion in place so typing in
   the primary pane retains focus. A current snapshot can still be queued or fail.
6. Reuse work only for compatible inputs. Key results by identity, draft, dimensions
   and applicable view options. Check request identity or generation before publishing
   asynchronous results. Prevent obsolete replies from updating another tab or mode.
7. Keep export separate. Wait for pending edits and use the latest source even when
   the preview intentionally shows an older snapshot.

See [snapshot logic](../../../../src/typescript/apps/studio/src/preview.js),
[refresh scheduling](../../../../src/typescript/apps/studio/src/editor/preview.js),
[Steps and match options](../../../../src/typescript/apps/studio/src/editor/preview-controls.js)
and [page rendering](../../../../src/typescript/apps/studio/src/editor/exports.js).

## View gizmo

Use [createViewControls](../../../../src/typescript/apps/studio/src/view-controls.js)
in a positioned host alongside the image. Keep the overlay fixed while the image
moves. The host owns view state, the redraw and the meaning of reset.

### Appearance and reuse

- Keep the container and icon buttons transparent and borderless, with no
  background panel, shadow or separators. This applies to extra actions
  such as zoom and full-window controls, including on hover.
- Use the [shared styles](../../../../src/typescript/apps/studio/src/styles/previews.css)
  for size, spacing and theme colors. Keep keyboard focus visible. The shared
  hover and focus hint may have an opaque background.
- Configure actions, layout and shortcuts through the component. Extend the
  shared implementation for a new arrangement and document it here. Avoid
  editor-specific overrides of gizmo styles.
- A command that changes the draft, such as **Capture current view**, can
  keep a separate labelled action button.

### Interaction

- The pad changes yaw and pitch by 15°. Yaw wraps, pitch clamps to ±90°.
  The default center action zeroes both angles. The manual viewport also resets
  zoom and pan. Composition resets to the selected draft view and reserves
  the left and right arrows for filmstrip navigation.
- Offer the camera/object switch only for two modes. A camera preset should keep
  its camera fixed while the sample turns. See the [capability table](editor-catalog.md).
- Extra actions provide a label, icon, callback and optional pressed, disabled
  and shortcut states. An unavailable action must ignore activation.
- The manual scene supplies a focusable keyboard target. Keep the overlay setting
  separate from keyboard access. Scope shortcuts to the viewport, respect modifiers
  and avoid capturing arrows in a text field.
- Generated subjects use a separate lower-right shape button. Cycle cube, sphere,
  dodecahedron, then cube. Retain size and view. Invalidate the affected preview.
  Actual model previews and browser thumbnails do not need a sample selector.

## Verification

Try manual refresh during an edit, toggle Auto off before its delay, then enable it
while stale. Repeat after changing primary views. Confirm focus, draft and dirty
state survive view changes. Check failed rendering, unavailable workers, cold caches,
changing render scale, switching tabs while waiting and returning to an edited page.
Use a dark model and a light floor when reviewing overlay legibility.
Run the [shared browser checks](../../../../src/typescript/apps/studio/tests/view-controls.mjs)
on each viewport to catch visible backgrounds, borders and shadows at rest
and on hover. Check the focus hint and the full-window layout where available.

## Explicit stills

The shared [still controls](../../../../src/typescript/apps/studio/src/editor/still-render.js)
keep the renderer selection in tab companion state. Requests carry a role
or a preset ID.
send a profile. Their modal owns the request and its abort signal. A result
never replaces the live image or changes the auto-refresh schedule. Asset
stills use the draft snapshot and current preview settings. A composition PNG
uses the temporary camera when it still matches the selected draft view.
ZIP exports use all named draft views. Both omit the editor highlight.

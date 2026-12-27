# Bricklib Studio

Read the [UI architecture and design guide](../../../../docs/internal/architecture/studio/index.md) and the [illustrated workspace reference](../../../../docs/public/reference/studio.md) before extending Studio.

Run [`just native-up`](../../../../infra/native/README.md) or start `just server` and
`just studio` in separate shells. By default Vite serves port 8764
and forwards /api to the native server on 8765. `just studio-build` emits dist
for the Compose proxy or `brickserver --ui`.

Start at [main.ts](src/main.ts). [API calls](src/api.ts), [English messages](src/i18n/en.ts)
and [icons](src/icons.ts) use TypeScript. Existing feature modules remain ES modules
in JavaScript so they can be typed incrementally. The editor entry point wires
callbacks for individual panels. Keep shared draft normalization and controls
independent of panel ownership. The stylesheet imports groups in cascade order.
Vite embeds the [SVG sprite](src/icons.svg) into the HTML shell at build time.

Run `just test-studio` for API tests and `just test-browser` against a running
example stack with Chrome. The Python verification includes source-level
regression checks. See [source editing](../../../../docs/internal/architecture/ui-source-editing.md).

## Shared 3D view controls

Use [createViewControls](src/view-controls.js) for a rendered viewport. Append the
returned element to a positioned host alongside the image so panning and zooming
leave the controls fixed. Recreate it when the host redraws. For example, a
camera-only panel can add a toggle below the directional pad.

```js
const controls = createViewControls({
  view: camera,
  keyboardTarget: viewport,
  onChange(next) {
    camera = next;
    redraw();
  },
  actions: [{
    label: "X-ray",
    icon: "x-ray",
    key: "x",
    active: xray,
    onClick() {
      xray = !xray;
      redraw();
    },
  }],
});
if (previewViewControlsEnabled()) host.append(controls);
```

The host owns rendering and persistence. The component normalizes yaw and pitch
in degrees and sends the full view to `onChange`. Pass `modes: ["camera", "object"]`
to offer both modes. A single mode hides the switch. Reset zeroes both angles
and keeps the mode. Provide `onReset` to handle the entire reset, including pan
and zoom, yourself.

Every action needs a label for its accessible name and hover and focus hint,
an icon name from the sprite and an `onClick` callback. Use `active` for toggles
and `disabled` to block activation while keeping the hint available. An optional
focusable `keyboardTarget` handles arrows, Home and action keys even if the
overlay is hidden. Supply a fresh target on each redraw to avoid duplicate listeners.

Follow the [gizmo appearance rules](../../../../docs/internal/architecture/studio/previews.md#appearance-and-reuse).
Keep the shared overlay transparent. Use `inlineActions: true` for a row of
actions under the pad. For a separate corner control, put a
`createViewAction` button inside a `preview-view-overlay preview-view-corner`
host. Both arrangements use the same icon and hint styles.

A persistent viewport such as [Composition](src/editor/composition-preview.js)
can pass a function as `view` to read the current angles on each step. Use
`controls.setActionsDisabled(true)` to suspend the extra actions while
rendering and `false` to enable them together. Set `arrowKeys: false` when
the host reserves arrows for navigation. Home and action keys still work.

See [asset previews](src/editor/preview.js) for mode switching and the
[manual editor](src/editor/manual-editor.js) for custom reset and selection controls.

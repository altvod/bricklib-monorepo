# Editor catalogue

[Studio guide](index.md) · [Type registry](../../../../src/typescript/apps/studio/src/state.js)
· [Mode mapping](../../../../src/typescript/apps/studio/src/foundation.js)

Use this as a lookup for existing patterns. Primary Editor content and companion
content can be visible together. Availability of a rendered result also depends
on backend capabilities. A dash means no dedicated companion or rotation mode.

The [Assets pane](assets.md#assets-pane-filters) can narrow geometries by port
and materialization status, and materialized bricks by material, geometry,
port, set inventory and assignment type.

## Library assets

| Kind | Editor content | Companion | Rotation | Sample selector |
| --- | --- | --- | --- | --- |
| Brick geometry | Model selector, edge rounding override, print direction override with formulas, offset, transformation templates, named connections | Brick (original or offset), Ports, Matching bricks, Materializations, Profile | Camera/object in Brick, Ports and Matching bricks | Profile PNG |
| Materialized brick | Geometry reference and material assignments | Brick, Profile | Camera/object in Brick | Profile PNG |
| Connection primitive | Rotation symmetry | — | — | — |
| Connection port | Provided and accepted placements, enactments | — | — | — |
| Transform template | Ordered transformations | Transformation | — | Yes |
| Material | Material properties, edge rounding, specular strength, light transmission with haze, independent print layers (height, strength and default vector), surface finish and repeatable speck colors, diameters and coverage | Material | — | Yes |
| Variable | Formula | Value | — | — |
| Camera preset | Camera type and parameters | Preview | Object | Yes |
| Lighting preset | Reflection environment, exposure, orientation, rotation, contrast, strip intensity, typed lights, hemisphere strength, ambient occlusion, environment reflections, directional and point shadow casting, directional angular size | Preview | Camera/object | Yes |
| Renderer preset | Engine, grouped settings, dependencies and reset controls from the server catalog | Sample or saved materialized brick, scene selector | Camera/object | Sample only |
| Scene preset | Camera, lighting and renderer references, environment | Preview | Object | Yes |

## Project assets

| Kind | Editor content | Companion |
| --- | --- | --- |
| Manual | Scene, steps, inventory, Connect (Immediate or Enact), Continue and Continue all enactments, Rotate and Repeat after completion | Steps |
| Composition | View, numeric instance list and rendering defaults | Selected view, [shared gizmo](previews.md#view-gizmo) with zoom, full-window control, thumbnail strip, Render menu with one-shot still, PNG and ZIP actions |
| Local stash | Copy, combine, materialize or dematerialize ordered runs with counts, placement and spacing | 3D preview or Inventory, creation from materialized bricks |
| Set | Brick rows with counts and extras, Export as stash, Scatter bricks, Calculator for temporary build groups | Inventory with optional extras, hidden in Calculator |
| Document | Ordered sections, page layout and layers | Pages, Export |
| Page format | Dimensions, orientation and margins | Page |
| Manual style | Manual rendering and presentation options | — |
| Document export profile | PDF conformance and registered or ICC output intent | — |
| Video | Canvas, ordered clips, arrangement storyboard, camera framing and orbit, sampled preview, inventory and layers | Export |
| Transition style | Reusable timing, paths, rotation and visibility | — |
| Video export profile | Video output settings | — |
| Manual animation style | Motion, overlays and timing | — |

Composition and its filmstrip follow each view's output dimensions. Stashes use
a 4∶3 frame, Ports a square and the manual scene a 3∶2 frame. See
[preview sizing](previews.md#size-the-image-frame).

A manual's own scene uses camera rotation, isolation and X-ray inside **Editor**.
It remains independent of the Steps inspection policy. A video uses its Export
companion for explicit output requests. A document has separate page inspection
and export modes.

**Connect** preselects eligible bricks and ports and offers compatible subassemblies
in Inventory. **New**, **Connect** and **Allocate** share the Inventory preview
and confirmation controls. See [selection and draft history](editing.md).

The set manual toolbar offers **Ignore set quantities** and **Usage**.
Inventory labels reflect the cursor. Usage requests totals for the full draft
on demand and leaves the cursor in place.

## Other workspace items

Studio configuration groups presets under Default presets, Brick Profile and
Composition. The reference editor shares a draft with Source, Metadata
and Diagnostics. It uses the configuration Check endpoint for both directions
of the visual/source conversion. Restore drafts from source and wait for pending
edits before switching views or saving. See [Studio defaults](../../../public/reference/project-configuration.md#studio-defaults).

CLI configuration uses Source, Metadata and Diagnostics. Only CLI and Studio
configuration appear in Structure and Assets. Skip saved tabs for startup files
when restoring a workspace.

Tag cloud
opens from Overview with a dedicated tool layout. When adding a kind, check the
registry, type icon, default primary view, companion modes, capability guards,
draft normalization, serialization, workspace restoration and browser fixtures.
Update this table along with any changed interaction or [preview policy](previews.md).

### External applications

Geometry, materialized brick, composition and stash editors place
`appendExternalApps` first in the header action bar. The project response supplies
names and capabilities. Hide unavailable actions, require saved assets and
disable empty or unresolved stashes. Preserve selection during editor redraws.
Track launches with the shared operation registry. Desktop plugin imports,
format conversion and vendor matching stay outside Studio.

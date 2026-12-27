# Studio workspace reference

Open [the example](../guides/first-project.md) to follow along. The left side of Studio
browses the project. The right side keeps your open work. You can change what you browse
without interrupting an edit.

![Studio with the Assets rail tab selected, transformation template cards on the left, the brick-01 geometry editor in the center and Brick preview on the right](studio/geometry.png)

## Find your way around

In the picture, read from left to right.

1. The **vertical rail** selects the contents of the main panel. **Assets** is selected.
2. The **main panel** is filtered to transformation templates. The cards here can supply
   steps to the open geometry.
3. The **workspace tabs** across the top show open items. The active tab is `brick-01`.
   An asterisk marks unsaved work. Right-click a tab for bulk closing options, including
   closing just the clean tabs.
4. The **primary pane** shows **Editor** for this geometry. **Source**, **Metadata**
   and **Diagnostics** are other views of the same item.
5. The **companion pane** shows **Brick**. Switch to **Ports** to inspect connections.
   You can keep a preview visible while editing the source.

### Where to start

| Rail tab | Use it to |
| --- | --- |
| Overview | Read project details or open **Tag cloud** as a separate workspace tool. |
| Structure | Browse the hierarchy. Right-click a category or asset for available creation and copying actions. A set offers actions for adding its manuals and documents. |
| Assets | Choose an item type and expand **Filters** to narrow the results. Open items or drag assets onto an editor. |
| Stashes | Collect counted bricks in this browser, combine collections and [preview their layout](#local-stashes). |
| Models | Browse library 3MF files and open or create their geometry definitions. Rescan after adding files to disk. |
| Operations | Expand running work to see progress and individual tasks. Download completed exports before clearing them. |
| Settings | Choose theme, thumbnail height, render scale, geometry color, generated object size and view controls. Refresh images or clear caches here. |

**Structure** and **Assets** can open the same workspace tab. Open **studio.yaml** for project-wide preset selections. A manual opens as an asset with its own **Editor** view. See
[building a manual visually](../guides/studio.md#build-a-manual-visually) for the action wizard.

## Edit Studio defaults

In **Structure**, expand **Configuration** and open **studio.yaml**.
This group also contains **cli.yaml**. Edit `project.yaml` and `orchestration.yaml`
in an external editor and restart the server to apply startup changes.
Choose a preset with the pencil and filter by name, or drag one from **Assets**.
Open a reference to inspect it. Clear it to restore inheritance. Check **Source**
to see the YAML and **Diagnostics** for unresolved selections. **Check** validates
the draft. **Save** creates or updates the file for everyone using the project.

[Studio defaults](project-configuration.md#studio-defaults) apply to future
previews and initial selections. In a scene preset editor, **Use Studio default**
applies the configured camera or lighting to the current draft. Browser settings
such as the Brick Profile layout stay local.

Both configuration editors show the [rendering contexts](project-configuration.md#rendering-contexts).
Clear a field to see its inherited value. **Brick Profile** offers a temporary
scene selector. **Export PNG**, document downloads and video exports use
the configured export renderer unless you select another one for the request.
The selection leaves saved assets and configuration untouched. In a manual
editor, **Compile manual** lets you select a renderer and download the
current draft as a ZIP with its manifest and step illustrations.

## Define geometry for a model

![Models selected on the rail, a new geometry in the workspace, its transformation templates expanded and a Brick preview](studio/models.png)

1. Configure [model directories](project-configuration.md#model-directories) in
   `project.yaml` and restart the server. Open **Models**, choose a library and filter to **Missing geometry**.
   Search by filename, suggested ID, existing geometry ID or tag. **Missing** counts
   files without a saved definition, including files with an open draft.
2. Select a model. A missing definition opens as an unsaved geometry in the usual
   workspace. A defined model opens its geometry or offers a choice of definitions.
   Use **+** on a defined model for another definition. Use **Open drafts** to resume.
3. Edit **Geometry ID** if needed. Studio suggests a name from the filename and adds
   a numeric suffix on conflicts. The path under the field shows where Save will write.
   Choose a file or drag another model from the same library onto the selector to
   change the file while keeping the offset and ports.
4. Expand **Transformation templates**. Drag a template onto a step to replace it
   or onto the append area to add its steps. The **+** on a template also appends.
   Edit the resulting steps independently. Use **Metadata** for tags.
5. In **Brick**, switch between **Offset** and **Original** to compare the preview
   with the untransformed file. The switch leaves the authored offset unchanged.
   Use **Refresh** for one update or enable **Auto-refresh**. Use **Ports** to inspect
   connection placements.
6. **Check** validates without writing. **Revert** resets a new draft to its starting
   definition. **Save** creates the YAML and opens the saved asset. **Save & Next**
   reuses the tab for the next missing model in the filtered library, skipping open
   drafts and wrapping around. When none remain it opens the saved asset.

A 3MF can have several definitions. A file without one is valid. **Issues** lists
preview errors encountered while browsing. The panel also reports missing directories
and references to absent or excluded files. Studio leaves the 3MF files untouched.

## Adjust ambient light

Open a lighting preset and find an **Ambient** light. Increase **Hemisphere
strength** to bring out the difference between upward and downward faces.
Increase **Ambient occlusion** to deepen shading at contacts and in recesses.
Increase **Environment reflections** to brighten highlights on curved surfaces.
Each control ranges from 0 to 1. Set all three to 0 for uniform ambient light. Use
**Refresh** or **Auto-refresh** to compare the preview as you edit.

## Adjust reflections

In a lighting preset, choose **Reflection environment**. **Current** retains
the original studio. **Soft Studio** gives broad reflections. **Product Studio**
adds narrow strips and dark panels. **High Contrast** makes edges stand out
against darker surroundings. Set **Environment reflections** above zero on
an ambient light.

For a flat pane, try moving **Rotation (°)** until a strip crosses the glass.
Decrease **Reflection exposure (EV)** if the reflection obscures the interior.
Reduce **Contrast** to soften differences between bright and dark panels, or
adjust **Strip intensity** to fine-tune narrow highlights. Use **World** for
a stationary studio or **Camera** to move the panels along with the camera.
Check a composition as well as the preview. Panel placement depends on the
size of the whole subject.

## Adjust directional shadows

Open a lighting preset and select **Cast shadows** for each directional light
that should cast a shadow. **Angular size (°)** controls the softness of distant
edges. Choose 0 for hard edges or increase the size for a wider transition.
Turning off **Cast shadows** preserves the size and leaves illumination enabled.
Enable shadows in the scene preset to see the effect.

## Adjust surface texture

In a material's **Surface texture** section, choose a **Finish**. **Automatic**
adds fine grain to opaque PLA only. **Smooth** disables grain. **Fine grain**
reveals controls for **Grain size (mm)**, **Color variation**, **Roughness
variation** and **Normal strength**. Zoom in on the rendered material to judge
the finish. Color swatches show pigment and specks without the lighting effects.

## Edit translucent plastic

Use **Edge rounding** on a material to choose **Default (0.12 mm)**,
**Disabled** or **Custom**. On a brick geometry, **From material** restores
inheritance. A custom geometry radius applies to every material on the brick.
Use the slider for small changes or type a value in millimeters. Inspect
a close view under reflected light to judge the edge width.

Under **Print layers**, turn **Layers** on for opaque or transparent
materials. **Layer height (mm)** controls spacing, **Layer strength** controls
the relief from 0 to 5 and **Default print direction** sets the local build vector.
Try 1.5 on matte plastic or 0.2 on clear inserts. Strong relief distorts
reflections and the view through clear parts. At a distance, fine ridges
blend into the surface roughness instead of forming bands.
Choose **Off** to hide ridges while keeping your settings. Fine grain
remains independent.

In a brick geometry, use **Model → Print direction** to override the
material. Choose **Material default** to remove the override. Both editors
offer X, Y, Z and **Custom**. Enter three numbers for materials. Geometry
components also accept [formulas](project-configuration.md#print-direction).
Expand **Build direction** in the preview toolbar to see the unit vector in
the original model frame. The diagram stays fixed when the camera moves.
A geometry preview uses a sample finish for explicit directions. Check
the materialized brick to see its actual filament settings. Zoom in to inspect ridges at their physical scale.

In a material, turn **Transmission** on under **Light transmission**.
For glossy printed plastic, try **Transmission weight** of 0.92, **Index of
refraction** of 1.47 and **Transmission haze** of 0.25. Set **Roughness** to
8% for sharp reflections. Adjust **Specular strength** above or below the
natural level of 50% to brighten or dim them. This control also works on
opaque plastic. Keep **Opacity** at 100% and **Metallic** at 0%. Check the effect in a composition with contrasting
objects behind the insert. A Cycles render shows the refracted view.
Saving the material affects every assignment that references it.

## Edit material specks

Open a material and choose **Add speck** for each color. Set its diameter in
millimeters and coverage in percent. Keep the total at or below 100%.
Use **Refresh** or enable **Auto-refresh** to inspect the rendered material.
The Assets card, material summary, brick assignments and Materializations
swatches magnify small specks so you can identify colors at a glance.
Use the 3D preview to judge physical size. The hex value describes the base color.

## Inspect connection positions and matching bricks

Choose **Ports** in a brick geometry's companion pane. The arrows point to
connection origins. Each arrow follows the connection frame, including when
you rotate the object. A dot in a circle means the arrow points toward you.
A cross in a circle means it points away.

* **Brick opacity** starts at 20%. At 0% you see only arrows. At 100% a wall
  hides the part of an arrow behind it. A shaft can remain visible through
  an opening. Reduce opacity to see recessed and rear connections.
* Adjust **Arrow size** or turn on **Show names**. Hover over a connection
  in the list or geometry editor to highlight its arrow.
* Select **All** or **None**, or toggle individual checkboxes. Click a name to
  isolate a connection. Click it again to restore your selection. The port ID
  opens its definition.

**Ports** works even if no compatible brick exists. Choose **Matching bricks**
to see the previous matching preview, select compatible geometries and adjust
their color, opacity and enactment. **Brick**, **Ports** and **Matching bricks**
share rotation controls. The arrow and matching selections are independent.

## Preview and export a brick profile

Open a brick geometry or materialized brick and select **Profile** in the companion
pane. Try the example geometry `brick-01` to see all six connections. The profile
uses the geometry offset and default camera even if you have rotated the **Brick**
preview. A materialized brick includes its material assignments and swatches.

The header shows the brick ID and overall X, Y and Z dimensions in millimeters.
The main view is followed by three quarter turns around Z and six orthographic
views at a common scale. Front looks from −Y, right from +X and top from +Z.

| Connections | Contents |
| --- | --- |
| Standard (default) | One X-ray thumbnail per named connection with its name and port ID |
| None | Only the header and ten brick views |
| Detailed | Adds the placement steps and their formulas in order |
| Auto | Includes formulas for up to six connections when the text and thumbnails fit comfortably, otherwise uses Standard |

Every thumbnail shows the same orientation as the main view. The circle marks
the connection origin. The same arrows as in **Ports** fade behind solid
surfaces and remain visible through openings.
Detailed keeps all entries, so dense cards may need zooming.

**Layout** sets the PNG size. Choose Landscape (3600 × 2400), Portrait
(2400 × 3600) or Square (3000 × 3000). Studio remembers the layout and
connection settings across bricks. Previews and exported PNGs always have
a white background, including behind transparent materials.

Use **Refresh** or **Auto-refresh** to update the pane after edits. Click the
card or choose **Expand** for a large view, then drag to pan, zoom in or out,
choose **100%** for actual pixels or **Fit** to see the whole card. **Expand**
and **Export PNG** use the current draft even if the pane is stale. The large
view also offers **Download PNG**.

## Create materialized bricks

![Two materializations of a connector shown beside the geometry editor and the material browser](studio/materializations.png)

Open a brick geometry and choose **Materializations** alongside **Brick**,
**Ports** and **Matching bricks**. Each card shows a saved brick that uses this geometry. Hover for
material IDs and part assignments. Click to open its editor or drag the card
as a materialized brick.

1. Choose **Find materials in Assets**, then drop a material anywhere in the
   list, including on an existing card. You can also click **Add materialized
   brick** and select a material in the dialog.
2. Review the [suggested ID](project-configuration.md#materialized-brick-ids).
   Changing the material updates the suggestion until you edit the ID yourself.
   If a brick already uses that material for the whole geometry, you can open it
   or create another with a distinct ID.
3. Choose **Create**. Studio saves a new single-material definition in the
   geometry's library and highlights its card. **Open in a new tab** starts
   unchecked. Enable it to edit the new brick immediately, for example to assign
   different materials to individual parts.

Save new geometries and ID changes first. Other edits can remain unsaved.
The cards show the saved geometry. **Refresh materializations** reads the project
catalogue again independently of the other preview controls.

## Work with a draft

| Control | Effect |
| --- | --- |
| Editor | Change structured fields or use a specialized editor when available. |
| Source | Edit the YAML or BAMS text. Studio waits for pending visual edits and parses changed YAML when you return to Editor or Metadata. |
| Metadata | Inspect owner, storage, references and usages. Available editing actions depend on the item. |
| Diagnostics | Review validation messages and affected files. |
| Check | Validate staged changes without writing files. |
| Save | Validate and write selected changes. Review affected references when changing an ID. |
| Revert | Discard changes and return to the loaded version. |
| Reload | Read the file again from storage. Review the discard prompt if you have local changes. |

Check and Save wait for pending visual edits. If Studio cannot parse your YAML,
correct it in Source before returning to the structured editor. Revert restores
both the loaded text and the visual controls.

The filename identifies storage. The ID in the source identifies the asset. Use the
explicit ID change action for a rename that updates references. Tag changes belong to
source edits. Switching tabs keeps your drafts. Studio can restore local workspace
state in the same browser. Save important work to the project before clearing browser data.

## Filter assets

The Assets heading, refresh button and item type stay visible as you scroll.
Expand **Filters** to choose an owner and enter tags separated by spaces or commas.
Results must match every tag and every active filter. Collapse the section to leave
more room for cards. Select a chip to remove one filter. The funnel with an × clears
all filters, including remembered choices, and keeps the selected item type.

- **Materialized brick** lets you search materials by ID alongside color swatches,
  choose a geometry, port or set, and select single or multi-material assignments.
  A match on any part includes the brick. **In set** checks the saved inventory
  regardless of which bricks the set's manuals use.
- **Brick geometry** lets you choose a port and show geometries with or without
  materializations across all linked libraries. **Port** matches the connection
  port definition used by the geometry. Both types share this selection.

For example, select **Materialized brick**, choose **example-accent-material**
and **set-001** in the bundled project. The two-color brick matches. Switch to
**Brick geometry** to browse shapes. The material and set apply again when you
return to **Materialized brick**. Studio remembers filter choices and whether
the section is open. Refresh reloads the catalog and filter options.

## Reuse assets

| What you want | What to do |
| --- | --- |
| Link an existing asset | Drop a compatible card, tree asset or draggable reference onto the reference field. Alternatively use the pencil to pick one. |
| Follow a reference | Choose the open-in-tab icon. An unresolved reference cannot be opened. |
| Remove an optional reference | Choose its clear action when available. |
| Reuse selected settings | Drop another asset of the same type on **Drop or select … to copy settings** or activate that area and choose one. Review the proposed changes. |
| Create a separate asset | Use **Copy** in the Structure context menu and supply a new identity. |
| Reuse transformation steps | Drop a template in a sequence. Its steps become editable copies. Later changes to the template do not propagate. |

### Lists and Add areas

Look for a dotted handle on the row and a final area with one or more **Add** buttons.
Each button creates the indicated type with defaults. The whole area can also receive
a drop in lists that support dragging.

| Drop location | Existing row from that list | Compatible asset from the browser |
| --- | --- | --- |
| Gap before a row | Move to that position | Insert there |
| Final Add area | **Append a copy** | Append a new entry |
| Reference field | Use a compatible asset instead | Set that field |
| Transformation step body | Use a gap to reorder | Replace just this step with the template's steps |

To move a row to the end of a list that only has gaps before rows, move the following
rows above it. Dropping on Add creates a duplicate. Video clips also have up/down buttons.
On clip and enactment handles use ↑ or ↓ to move one position and Enter to append a copy.
A copied name can acquire a suffix such as `-copy-2`.

Try this in the example without saving.

1. Open the **Brick geometry** `brick-01`. Filter **Assets** to **Transform template**.
2. Drag `rotate-quarter-z` to the **Add** area under **Offset**. The identity step remains.
3. Drag the rotation handle to the gap before Identity. Now drag the handle to Add
   to duplicate the rotation. Check the sequence in **Source**.
4. Use **Refresh** to inspect the result. Choose **Revert** to discard the exercise.

Other accepted pairs include a materialized brick in a set, a connection port in
a geometry and a connection primitive in a port. A rejected target leaves the draft
unchanged. A reference field inside a row can accept a different drop from the row itself.

## Resize a preview

Drag the Composition divider to change the space available for the preview.
The frame keeps the view's output proportions. For example, set **Width (px)**
to 320 and **Height (px)** to 480 under **Defaults**. A view using those defaults
stays portrait in the filmstrip and in full window. Resizing the pane leaves
the exported dimensions unchanged.

## Choose when to refresh

**Leave Auto-refresh unchecked for manual control.** The first preview can load when
you open a tab. Later edits can mark the preview **Stale**. Finish a group of edits,
then click **Refresh** once. The result uses the current draft. It does not save it.

| Control or indicator | Meaning |
| --- | --- |
| Refresh | Request the latest draft now, in either mode. A cached result may be reused. |
| Auto-refresh on | Catch up, then refresh after a short pause in editing. This is useful for visual adjustments. |
| Auto-refresh off | Stop scheduled updates. A request already in progress may finish. |
| Stale | The displayed input differs from the current draft or port choices. This is separate from the unsaved asterisk. |
| Queued or rendering | The request is pending. A cleared Stale indicator alone does not mean rendering succeeded. |

Rendered asset previews and document **Pages** have a per-tab switch when rendering
is available. Manual **Steps** has a separate switch shared across manuals in this
browser. Refresh stale Steps before using **Edit step**. The interactive manual scene
still responds to selections and edits in manual refresh mode.

View changes can request new images independently. Settings → **Refresh** for preview
images, **Assets → Refresh**, and the editor's **Reload** have different scopes.
Export uses the current draft even if a preview is stale. It requires an explicit action.
Local information such as a set inventory or page outline does not need a render switch.

## Local stashes

Open **Stashes → New stash** and choose **Materialized**. In the example project,
switch to **Assets** and drag `brick-01-default`, then `brick-02-default`, then
`brick-01-default` again into the open stash. **Inventory** shows two different
bricks with counts of two and one. **3D preview** shows all three in drop order.
You can also use **Add brick**. Increase a count to append copies or decrease it
to remove the most recent copies. Select a brick ID to highlight its copies.

**Linear** places each brick to the right of the last. **Square** adds a column
on the right, then a row at the top. Each cell fits the largest footprint.
Set the gap in millimetres. Drag to orbit, Shift-drag to pan and scroll to zoom.
The first layout renders automatically. After edits, choose **Refresh** or
enable **Auto-refresh**. Drag the divider to resize the panes. Double-click
it to restore the initial split. **Inventory** always shows the current counts.

A materialized brick stash starts with the **Composition** scene in Studio
defaults. **Create composition** saves the selected scene and current placements.
**Create set** creates an empty set and opens the counted inventory as a draft.
Review the aliases and **Save**. Both assets are independent of the stash.
A **Geometry** stash accepts only brick geometries and uses the geometry preview
color. Both asset types require materialized bricks. Empty a stash to change type.

Stashes save automatically for this project in this browser. Clearing site data
removes them. Deleting a stash leaves created assets untouched. Missing references
remain in the inventory until removed. Use **Delete stash** in the editor to
remove the local copy.

### Create a stash from other items

Each action opens a new local stash and keeps the originals. Use the stash
header or right-click a stash in the list.

- **Export as stash** in the set editor uses the current inventory, including
  unsaved changes. Choose **Include extras** to add replacement parts. Empty
  rows drop out. Aliases for the same brick share one inventory count.
- **Copy stash** preserves the order, spacing and placement. Edit the suggested
  name to distinguish variations.
- **Combine stashes** joins two or more stashes of one type. Add them in the
  desired order or move them with the arrows. Counts add up. The first stash
  supplies the initial placement and gap.
- **Dematerialize** replaces each materialized brick with its geometry. Copies
  with different finishes now share a count. This also works for multi-material
  bricks. Keep the original to retain the finishes.
- **Materialize** applies one material to a geometry stash. Choose it or drag
  it from **Assets**. Each fraction shows how many distinct geometries have an
  existing single-material match. Choose between duplicate matches. For a
  missing match, open **Materializations** on the geometry, create the brick
  there if needed, then return to the stash and try again.

For example, export **set-001** as a stash and dematerialize it. The example
has single-material bricks for the block and connector. Its two-color brick
does not qualify. Remove that geometry from the new stash to materialize the
remaining two with `example-material`.

## Open a scene in a desktop application

After configuring desktop access for [Docker](../../../infra/docker/README.md#desktop-applications)
or [native](../../../infra/native/README.md#desktop-applications) startup,
save a brick geometry or materialized brick and choose **Open in** in the editor.
For a stash, choose **Open in** in the top action bar. Copies, placement and spacing
come from the stash. Geometry preview colors are for display only.

For a saved composition choose **Assembled** to preserve relative positions or
**Individual bricks** to lay the pieces out separately. Check **Operations**
for progress and warnings. Cancel before the desktop application opens.
Opening a scene gives the desktop user a copy of the models.

## Scatter bricks

Both `just docker-up` and `just native-up` include scattering by default.
For a standalone server, run `just scatter-server` in place of `just server`.
Save the set, open its editor and select **Scatter bricks**. Choose a
composition ID, seed and inventory. The scene selector starts with the
**Composition** default from **studio.yaml**. It controls the new composition's
appearance. Select **Preview** to inspect the result. Change the seed and
preview again for another pile.

**Create composition** saves a set-owned snapshot with a cropped cover and
an overview. Both use a fixed floor at Z = 0. Choosing an existing ID in the
same set offers **Update draft**, keeping its saved views. Review before
saving. The physics engine is only needed to generate new placements.

## Review a set inventory

Open **set-001** in the example project. Each **Bricks** row shows the referenced
brick beside its alias. **Inventory** shows the same entries in order, with a
quantity on each image and the alias and brick ID below. Hover over a shortened
label to see it in full.

Change the count for **block** from 4 to 5. Its badge changes to **×5** and
**Total bricks** rises from 10 to 11 before you save. Two aliases for the same
brick keep separate tiles. Images use the saved materialized bricks.

In a set manual, **Ignore set quantities** lets you exceed stock for this tab.
**Usage** compares allocations across the whole draft with the saved set.
See [Build before deciding quantities](../guides/studio.md#build-before-deciding-quantities).

Use **Extra** to reserve replacements. **Packed** totals regular and extra
copies. **Include extras** in Inventory changes only the preview badges.
The editor keeps zero-count entries visible so you can edit their aliases.

### Calculate brick counts

Open **Calculator** on a set. Enter how many copies of each model to build
in each group. Leave a cell empty or enter zero to skip it. Build the models
within one column together. Reuse the same bricks for the next column.
For example, enter one truck in Group 1 and two trucks with one trailer
in Group 2. Studio totals the bricks in each column, then takes the largest
quantity for each brick. The same manual can appear in several groups.

**Each separately** creates one group per manual. **All together** puts
one copy of every manual in a single group. Both replace the current groups.
The calculator uses open manual drafts and saved copies of closed manuals.
Usage includes allocated pieces still in the buffer. Fix any errors in
selected manuals before applying.

**Increase only** fills shortages and preserves surplus. **Set exactly**
also reduces surplus and sets unused entries to zero. Aliases sharing a
brick pool their quantities. Increases go to the first alias and reductions
start at the last. Review the split in the Brick column. Extras remain
unchanged and never contribute to a build.

**Apply counts** updates the set draft. Review it in **Editor** or **Source**
and use **Save** to write the set. Combinations survive switching views
and workspace tabs. Closing the set or reloading the browser clears them.

## Edit renderer quality

Open **Renderer presets** in Assets. Selecting an engine shows its settings
in collapsible groups. Hover over a field for help. Use the arrow beside a
field to remove its override, or **Reset to defaults** to remove all overrides
for that engine. Changing engines clears settings specific to the old engine.
Save the preset to apply it to scenes that reference it.

In the right pane, choose **Sample** or search **Subject** for a saved
materialized brick. You can also drag a brick from Assets onto the preview.
The sample uses the standard shape button and generated object size. **Scene**
starts with the project default. It supplies the camera, lighting and environment.
The renderer always comes from the current draft when you refresh.
Subject, scene and orientation stay with the tab and are omitted from the preset.

Opening a preset or choosing another subject, shape or scene renders once.
**Auto-refresh** starts enabled for lightweight configurations. With Cycles
or expensive settings, use **Refresh** after an edit or enable **Auto-refresh**.
While rotating, **Navigation preview** identifies a temporary Pyrender image.
Refresh to see the edited renderer at that angle when Auto-refresh is off.

Scroll over the image to magnify pixels, drag to pan and double-click to reset.
**Download PNG** renders the full view at preview resolution using current
settings, including unsaved edits. Magnification only affects the display.
The footer shows the engine, resolution and render time. A cached result
shows the original duration when available, including worker scheduling time.
Cancelling stops waiting for the preview. Submitted work may finish on the host.

See [renderer settings](project-configuration.md#renderer-presets) for sampling
limits, light paths and automatic preview behavior.

## Render a still

Open **Render ▾** in a composition or supported asset preview. Choose
**Preview**, **Export** or a named renderer preset. The menu starts with
the configured export renderer. Changing it leaves the scene
and automatic preview unchanged.

- **Render once** opens a separate preview with a PNG download.
- **Download PNG** renders the current view.
- **Export all views (ZIP)** renders every named composition view.

Cycles requires [Blender](rendering.md#optional-blender-installation) on
the render host. Studio shows availability in the menu. Camera movement
and thumbnails use Pyrender.

## Inspect a preview

![Scene preset with upper-right direction controls and a lower-right sphere selector](studio/scene.png)

The **view gizmo** in the upper-right turns by 15° per click. The center resets
orientation. Where two rotation modes are available the icon below the pad shows the
current mode. Its hint names the next one. Camera rotation moves the viewpoint.
Object rotation turns the preview subject. Neither writes an authored transformation.

The **shape button** in the lower-right cycles cube → sphere → dodecahedron → cube.
Its icon shows the current shape. Hover or focus it to see what comes next.
Use **Settings → Generated object size** to change the sample size in millimeters.

| Preview | Rotation | Sample shape |
| --- | --- | --- |
| Brick geometry, including Ports and Matching bricks, and materialized brick | Camera or object | Actual model |
| Material and transform template | No directional pad | Selectable |
| Camera and scene presets | Object | Selectable |
| Lighting preset | Camera or object | Selectable |
| Manual scene | Camera | Assembly |

![Manual editor inside the manual workspace tab, beside its independent Steps companion](studio/manual.png)

**Connect** selects the first available brick and port on each selection screen.
Check the highlighted choice and choose **Confirm**, or select another tile first.
For a new inventory brick, Studio prefers the last port used to attach that geometry,
even in another material, if the port is compatible.

In **New**, **Connect** and **Allocate**, Inventory previews the first matching
brick. Buffered bricks come first when available. Use **Confirm** or Enter to
accept the suggestion. Clicking any brick tile advances immediately, including
the highlighted tile. Search, order and quantity
changes reset the selection to the first match. **Back** restores the previous
selection. Use **Deselect** to clear it.

When both bricks and subassemblies fit, **Subassembly…** appears first in Inventory
and stays there during searches and sorting. It opens the group picker immediately
and is never preselected. If only subassemblies fit, Studio
opens their list directly.

In **Connect → Review**, choose **Immediate** for the finished pose or **Enact**
to show an intermediate pose. Enact requires a configured motion on either
port. Choose the default or a named motion. Leave the enactment name blank
unless you want to continue it individually.

Keep immediate connections and enactments in separate steps. You can enact
several independent connections on one subassembly in the same step. Choose
**End step & continue all** to preview the next step, or **End step** followed
by **Continue all enactments**. Confirm to continue every motion by one stage.
Use **Continue** on named entries for individual control. Continue all pending
motions before ending a continuation step. Tags and buffer checks are allowed.
If stages remain, continue them in the next step. Once every enactment finishes,
you can **Rotate** and **Repeat** in that same step. Rotate first to give the
copies the new orientation. Combining a continuation with repetition requires a
manual style that allows complex step results. Start a new step for further
connections or allocations. Source editing supports more flexible ordering.

In the manual viewport drag to pan, scroll to zoom, and focus the scene to use
arrow keys, Home, I for Isolate and X for X-ray. Reset also restores pan and zoom.
Isolate needs a selection. Use the manual's **Rotate** action to author a physical
turn. Hiding the gizmo in **Settings** leaves the manual viewport shortcuts available.

Hover a control or move keyboard focus to it for hints. Escape dismisses the shared
hint. Some specialized controls use native browser help. If a render fails, read the
message, correct the draft and refresh. **Retry step** targets a failed manual image.
See the [Studio guide](../guides/studio.md) for a complete assembly workflow.

## Compositions

Floor position applies across all views when the scene preset enables a floor.
In Rendering defaults, choose Bounding box, Lowest vertex or Fixed world Z.
For a simulated pile, set Floor Z (mm) to the physical support height.
Choose the scene preset separately to change lighting and outlines.

Open **assembled-line** under **Structure → composition** in the basic
example. The left pane edits the draft. Select a thumbnail on the right
to switch views, drag thumbnails to reorder them or use **+ View** to add one.

- **View** edits the selected camera, framing and output overrides.
- **Instances** lists placed bricks. Filter by ID or brick, or use **Compact**
  and click a transform to expand it. Enter numbers in the left column for
  position in millimetres and the right column for rotation in degrees.
  Focus a field to see its full precision. Drag a handle between rows to
  reorder, or onto **Add brick** to duplicate. Drop a materialized brick
  between rows to insert it or onto a selector to replace its reference.
- **Defaults** sets the shared camera, scene, output and floor settings.

Drag the preview to orbit, Shift-drag to pan and scroll to zoom. Pan and
zoom require a directional camera. The upper-right gizmo turns the view in
15° steps. Use **−** and **+** below it to zoom. With the preview focused,
press **Home** to reset, **F** for the full window or the left and right
arrows to switch views. Press **Esc** to return. Turn off **Auto-refresh** to batch edits before
choosing **Refresh**.

**Capture current view** transfers temporary navigation to the draft,
including the fixed crop for a directional camera. **Reset view** discards
temporary navigation. **Download PNG** renders the current view, including
temporary navigation.
**Export all views (ZIP)** uses the draft's named views. Neither includes
the focused brick outline. **Save** persists draft changes.

In a manual's **Editor**, choose **Export as composition** and **Prepare**.
Studio processes the whole draft and asks which subassembly to use if several
remain. Finish pending motions first. Buffered bricks are excluded.
New compositions start with the manual style and four camera angles.
Without a manual style, Studio uses the **Composition** scene default.
Using an existing composition ID in the same scope stages replacement
placements for review. Its views are preserved. Save or revert any earlier
edits to that composition before updating it.

## Preview an arrangement animation

Open the basic project's **arrangement-tour** video, or choose **Add arrangement** in a video editor.
Pick the initial source and add transitions. Every destination is also the next source. Moving a
transition moves its destination and incoming style together. Open **Clip settings** to choose stock,
shared leftovers and a scene preset. Select a transition style or expand the motion controls to
override individual fields.

Open **Clip settings** → **Camera framing**. Choose **Static** for a constant scale, **Dynamic**
to follow the pieces or **Cinematic** for a pull-back and push-in. Static framing can fit the
motion, fit selected arrangements or use an explicit target and viewport width. The orbit
remains independent. A whole-clip fit may take longer to preview because it samples every frame.

Choose **Preview clip** or enable **Auto-refresh**, then select an arrangement button or drag the frame slider and release it.
The preview shows the 3D layer at the export profile's frame rate. The table shows available,
primary, leftover, hidden, incoming and outgoing quantities for each brick. The **Export** tab
renders the complete draft including other clips and overlays. See [Arrangement animations](video.md#arrangement-animations).

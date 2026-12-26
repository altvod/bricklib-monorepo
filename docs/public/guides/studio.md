# Working in Studio

See the [illustrated workspace reference](../reference/studio.md) for tab levels, drop targets and manual versus automatic refresh.

Start the local stack with `just local-up`. Open the [Studio workspace](http://127.0.0.1:8764/).
**Structure** follows project folders and sets. **Assets** lists editable definitions.
Select an asset to open a tab. For the basic project try `brick-01-default` and
inspect its geometry reference. Open the referenced asset to inspect its ports.

Use the visual controls where available or switch to **Source** for the underlying
YAML or BAMS. Changes stay in the draft until you save. Editing tags changes the
source. Renaming a file changes storage. Changing the declared ID is a separate
action that can affect other files. Review diagnostics and affected references
before saving. Saved edits reach the files mounted on the host.

Use the preview controls to inspect a draft. Document and video file exports run
in the background. **Operations** shows the stage, assigned tasks and errors.
Download completed artifacts before clearing the cache. Use **Settings** for preview
preferences and cache management. Keep a separate copy of the example when
experimenting with changes you do not want in Git.

## Manual previews

Open the example manual `three-block-line` in **Structure**. The **Steps**
panel shows images as each batch finishes. Expand a step to prioritize its
pending batch. If a render fails, use **Retry step** to request only that image.
Changing the draft or manual style cancels obsolete preview requests.

## Build a manual visually

Open a manual and select **Editor**. The scene shows the active subassembly at the end
of the selected step. Use the step list or expand an entry under **Steps** and choose
**Edit step**. Choose **At end** to append to an existing manual.

1. Choose **New**, confirm the highlighted brick or click any brick to continue.
   Name the first brick and subassembly. Confirm
   to start construction. **New** and **Connect** put each inventory allocation
   directly before its use in the current step. Choose **End step** when you want
   the next action to start a separate step.
2. Choose **Connect**. The first eligible brick is selected. Confirm it or pick
   another in the scene or grid and confirm. Studio selects the first free port.
   Check the arrow and confirm. Port thumbnails keep the scene orientation. Use **X-ray** to see a
   hidden arrow or **Isolate** to hide surrounding bricks. If no brick can accept
   a connection, the wizard explains why and lets you cancel.
3. Check the highlighted inventory or buffer brick in the viewport. Choose
   **Confirm** or press Enter to use it. Clicking any brick uses it immediately.
   To join a subassembly instead, choose **Subassembly…** at the start of Inventory to see
   compatible groups. In a set, the quantity shows what remains at this point in the
   manual. Suggestions favor recent matches on the same materialized base and
   connection primitive, then similar shapes and material combinations.
4. Check and confirm the moving port. Studio selects the first compatible port
   unless it can reuse the last moving port for a new brick of this geometry.
   For example, attach a connector by its bottom port. The next connector
   starts with bottom selected if it fits. Try different orientations. Choose **Immediate** for final placement.
   Choose **Enact** for a staged connection. After confirming, use **End step &
   continue all** to review the next stage. **Add port pair** lets you
   constrain a subassembly attachment at more than one point.
5. Confirm to update the draft, or cancel to abandon the candidate. Keep adding
   actions or choose **End step**. **Clear step** restores the draft as it was
   when you opened the current step. **Undo** and **Redo** cover visual edits.
6. After the last enactment finishes, try **Rotate** followed by **Repeat**
   before ending the step. The copies inherit the completed assembly's pose.

**Switch** changes the group you are working on. **Rotate** changes its physical pose.
**Repeat** creates additional copies. **More** includes insertion before the current
step, explicit allocation, tags and checking for leftover bricks. The **Edit** button
on a statement exposes its port and rotation fields when available. Use **Source**
for indirect references or expressions that require editing several statements
together. An earlier change must still allow later steps to run.

Choose **Deselect** to clear a brick or port selection. Outside Inventory you
can also click the selected item again or click empty space in the scene or gallery. Escape clears a selection
first and cancels the action when nothing is selected. Clearing a selection keeps
earlier choices, the camera and your search. A preselected port stays cleared
until you select it or re-enter the page.

### Build before deciding quantities

In a set manual, check **Ignore set quantities** in the Editor toolbar to use
more copies of the listed bricks. You can also change it while picking inventory.
**New**, **Connect**, **Allocate** and **Repeat** still respect the set's brick
types and the usual placement rules. The picker shows **used / in set** through
the selected step. For example, **4 / 4** means you can select a fifth copy
while the option is checked.

Finish or cancel the action and choose **Usage** to count the entire draft,
including later steps, repeated copies and allocations still in the buffer.
Five copies against four in the set show **1** under **Additional needed**.
Check the buffer for unused allocations before finalizing the quantities.
Open the set’s **Calculator** and enter one build for the manual. Choose
**Increase only** and **Apply counts** to supply missing copies.

Uncheck the option to prevent further increases beyond stock. Existing extra
copies stay in the manual. The option starts off in each newly opened tab.

### Joining subassemblies at several ports

Choose the primary connection and orientation first. **Add matching pairs** at
the bottom of the list finds other free ports that align in the final pose,
even when **Enact** shows the parts separated. Only clicking this button
adds suggestions. It keeps existing pairs and skips competing matches for the
same port. Use **Add port pair** to choose among those matches yourself.

Click a pair to highlight its endpoints. Click the scene background to clear
the highlight and keep the pair. **Edit pair** and **Remove pair** affect
one secondary connection. **Clear suggested pairs** keeps your manual choices.
If a new orientation invalidates a pair, remove it or restore the orientation.
Run the search again to find matches for the new pose. **Confirm** records all
pairs together as one connection action.

### Inspecting the scene

Hover over a view button or focus it with Tab to see its hint. The arrows in the
upper-right corner turn the view by 15° per click. In brick previews the button
below the arrows switches between camera and object rotation. The manual editor
rotates the camera only. Use **Rotate** in the action bar to record a physical turn.

Drag the manual scene to pan and scroll to zoom. The center **Reset view** button
restores the camera, pan and zoom while keeping your selection, **Isolate** and
**X-ray**. Camera changes never add manual steps. With the scene focused, use
the arrow keys to turn, Home to reset, I to isolate and X for X-ray. These keys
also work when **Settings → View controls** is off.

For a short exercise, open a fresh manual, choose the example block, then attach
the connector's bottom port to the block's right port. Switch to **Source** to see
both allocations and the connection. Confirmed edits remain unsaved until **Save**.

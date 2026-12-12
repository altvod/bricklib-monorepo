# Working in Studio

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

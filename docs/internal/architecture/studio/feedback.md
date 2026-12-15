# Feedback, dialogs and operations

[Studio guide](index.md) · [HTTP contract](../../../../contracts/api/README.md)
· [Task semantics](../../../../contracts/tasks/README.md)

## Choose the feedback surface

| Condition | Surface and expected behaviour |
| --- | --- |
| Empty workspace | Say that no item is selected. Keep browsing available. |
| Empty filtered browser | Show no matches and make active filters removable. |
| Empty collection | Keep Add actions available where the schema permits creation. |
| Loading source | Keep the item identifiable. Guard input until source is ready. |
| Unsaved change | Mark the workspace tab and enable appropriate actions. |
| Stale preview | Mark the affected companion. Preserve the draft and provide Refresh. |
| Invalid draft | Show actionable detail in Diagnostics, including source position or field where available. |
| Failed rendering | Show the error at the preview. Offer targeted recovery such as Retry step. |
| Missing capability | Explain why a control is unavailable. Avoid a spinner that can never finish. |
| Background job | Display progress and terminal result in Operations. |

Do not equate transport success with a valid edit. Do not represent an unrendered
preview as a failed save. Distinguish an old image from an invalid draft. Announce
status changes without taking focus from a user typing in another pane.

## Menus and dialogs

- Structure actions depend on the target category, asset kind and parent. Opening
  a context menu must keep the clicked row in place.
- Workspace tab menus operate relative to the tab that was clicked. Protect busy
  and dirty tabs in group operations.
- A creation or copy dialog shows proposed identity and destination. Maintain focus,
  caret and the newest input while asynchronous checks run. A superseded validation
  result must not enable an invalid action.
- A staged change dialog names the operation and affected changes. Distinguish
  validation, writing, reverting and reloading.
- Constrain dialog size to the viewport and scroll its body. A pointer gesture that
  starts in the dialog and ends over the backdrop should not dismiss the dialog.
  Provide a visible dismiss action. Restore focus to the invoker where it still exists.
- Use enlargement for inspection. Page navigation in an enlarged preview should
  retain the underlying draft and editor location.

## Long-running operations

Users can leave the initiating tab to inspect other work. Preserve expansion and
selection across polling updates. Keep progress distinguishable with words and
quantities as well as color. Render child tasks within the operation, cap long
detail lists and tolerate missing parents. Terminal failures should retain their
message. A completed export provides a download action. Clearing the operation
list and clearing render caches are different commands.

See [operation presentation](../../../../src/typescript/apps/studio/src/editor/operations.js)
and [exports](../../../../src/typescript/apps/studio/src/editor/exports.js).
Exercise a pending request, success, failure, dismissal and switching tabs during a job.

# Shell, navigation and layout

[Studio guide](index.md) · [Shell markup](../../../../src/typescript/apps/studio/index.html)
· [Layout styles](../../../../src/typescript/apps/studio/src/styles/base.css)

```text
Application shell
├─ Main panel
│  ├─ Heading
│  ├─ Vertical rail                 selects one main section
│  └─ Active section                heading, actions, filters, content
└─ Workspace
   ├─ Tab strip                     selects one open item or tool
   └─ Active tab
      ├─ Header                     identity, owner/type, actions
      └─ Editor workspace
         ├─ Primary pane            view tabs and one active view
         └─ Optional companion      modes, contextual controls and content
```

The two panes are siblings. Changing the primary view need not change the companion.
A specialised editor may contain its own scene, wizard, galleries or tabs. These
belong to the editor. They do not add destinations to the rail.

![Main panel filtered to templates while a different asset type is active](../../../public/reference/studio/geometry.png)

## Decide where functionality belongs

| Scope and lifetime | Surface | Example |
| --- | --- | --- |
| Project context needed while editing other items | Main panel section | Assets |
| Project-wide activity that needs workspace space | Tool tab opened by an action | Overview → Tag cloud |
| One persistent item | Workspace tab keyed by identity | Manual or project configuration |
| Different representation of that item | Primary view | Editor, Source, Metadata, Diagnostics |
| Support that must coexist with any primary view | Companion | Manual Steps |
| Choice between supporting displays | Companion mode | Brick, Ports or Materializations |
| Particular field or current wizard step | Local component | Transform sequence or port tiles |
| Short decision requiring confirmation | Dialog | Select settings to copy |
| Long-running work with a life beyond a tab | Operations | Export |

Use these questions first. Does the user need to keep another item open alongside
this feature? Is there an existing asset that owns the draft? Should the content
survive a switch to Source? Would monitoring obstruct editing?

## Composition

- The rail switches Overview, Structure, Assets, Stashes, Models, Operations and Settings in place.
  Overview links to tools. Structure follows placement. Assets filters across owners.
  [Models](../../../../src/typescript/apps/studio/src/model-browser.js) lists files
  by library and resolves them to zero or more geometry assets. A new definition
  has a temporary tab identity so changing its suggested ID keeps the draft open.
  Its [model selector and template bank](../../../../src/typescript/apps/studio/src/model-controls.js)
  belong to the shared brick geometry editor.
- The workspace can be empty. Opening an already open identity activates it.
  The tab strip supports individual close and context actions for all, others,
  tabs to the right and clean tabs. Protect dirty tabs and skip busy tabs.
- Regular item headers group Reload, Revert, Check and Save. Tools can own a
  different layout. Keep the owner and item kind readable when IDs coincide.
- At desktop widths the shell starts with a 300 px main panel including a 48 px rail.
  When present the companion generally takes 32% with a 220 px minimum.
  See [pane styles](../../../../src/typescript/apps/studio/src/styles/previews.css)
  for the actual grid. Avoid duplicating width constants in editor code.
- Give panes independent scroll containers. Preserve position by tab and view.
  Let controls wrap within the available pane. Keep a section header and its actions
  aligned when expanding a row. Check small windows and long IDs.
- The [editor entry point](../../../../src/typescript/apps/studio/src/editor.js)
  connects panel callbacks. [Editor rendering](../../../../src/typescript/apps/studio/src/editor/editing.js)
  selects the active tab and builds the shell. [View selection](../../../../src/typescript/apps/studio/src/editing.js)
  and [companion modes](../../../../src/typescript/apps/studio/src/foundation.js)
  determine which controls appear.

**Gap.** The rail and tab strips use buttons with partial tab semantics. Test
keyboard navigation directly. A tablist role alone does not provide arrow-key
navigation or manage focus after a redraw.

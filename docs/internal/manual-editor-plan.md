# Visual manual editor implementation plan

Keep draft BAMS authoritative. Studio handles navigation and selections. Python resolves references,
evaluates candidates, edits source and renders the scene. Only the normal asset save writes files.

1. Add parser-backed spans and targeted source edits. Test comments, line endings, semicolons and unchanged source.
2. Replay to a cursor. Expose live groups, placements, usable references, inventory, pending motion and speculative actions.
3. Render a working scene with depth-tested arrows, selection emphasis and isolated thumbnails at the same camera orientation.
4. Integrate Editor before Source, the existing Steps companion, viewport, step header, wizard, history and draft lifecycle.
5. Exercise New and Connect, same-step allocations, port-first selection, orientation, naming, cancel and end step.
6. Rank legal inventory using primitive roles, exact recency, geometry, material substitutions and local history.
7. Add rotate, switch, merge, repeat, enactment, continuation and grouped connections.
8. Support earlier step edits, insertion, removal and safe renaming. Preserve complex handwritten expressions and check downstream execution.
9. Refine picking, navigation, camera, caching, responsiveness, stale requests and diagnostics.
10. Verify generated manuals, source integrity, browser interactions and rendered output. Document usage, API and remaining limits.

Acceptance requires building and reopening the bundled example workflow, inspecting multiple assemblies,
confirming preview isolation and undo, preserving existing scripts and running relevant repository checks.

## Implementation record

- Phases 1–2 use original-source offsets and snapshots from the existing interpreter and assembly processor.
- Phases 3–5 use batched worker renders, selection masks and a draft-only Studio wizard.
- Phase 6 uses deterministic ranking, including role-aware exact matches and per-part material substitutions.
- Phases 7–8 cover rotation, copies, merges, simultaneous pairs, motion, scoped names and downstream replay.
- Phases 9–10 cover input, thumbnail batching, stale responses, guide updates and automated checks.

Regression coverage lives in tests/test_manual_editor.py, the Studio manual-editor browser test
and tools/integration/smoke.py. The browser builds the seven-step line from an ID-only draft.
The integration test renders an isolated arrow thumbnail and a pickable assembly through Compose.
A separate disposable native project verified saving, reopening and rotating a staged connection.

Visual editing supports common statements. Advanced bindings without accessible handles need Source.
Approach arrows show net displacement to final placement. They do not trace arbitrary curved motion.
Inventory ranking is heuristic. No hit-rate target was established.

Original implementation checks passed with just verify, just test-render, just test-integration and
just test-browser. A fresh Chrome session reopened the full wizard-authored example
with identical source. The CLI accepted syntax and produced 11 visible step outputs
during validation. A read-only cursor check also replayed a 98-step, 102-brick set
manual. Large-manual recommendation accuracy and frame latency were not benchmarked.

---
name: bricklib-bams
description: Author or diagnose Bricklib BAMS assembly manuals, including allocations, port placement, set aliases and staged enactments.
---

Read docs/public/reference/bams.md and the selected project's library and set definitions. Check port names against the chosen geometry. Resolve global $$ IDs in project manuals and $ aliases in the selected set. Preserve the declared manual ID unless the task includes a rename.

Prefer one allocation step for parts consumed together. Separate continuations when the intermediate pose teaches a distinct motion. Keep related pieces together unless visibility requires more steps.

Run just cli project --project-dir PROJECT manual validate ID --syntax-only and repeat without --syntax-only to check references and placement. Supply --set SET for a set manual. Review the rendered result if the task concerns appearance. Keep private model files out of commits.

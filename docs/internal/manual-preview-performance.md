# Manual preview measurements

Measured locally on Apple Silicon using Docker Desktop and software OSMesa.
The test used a disposable copy of the at-sets Cube Nouveau House manual and
its local models. Timings are observations on this machine, not targets.

## Failure and fix

The previous single playback reached 2,924,444 KiB peak resident memory after
24 steps and exited with code 137 under a 3000 MiB container limit. A separate
trace of the last scene found 2,199 shader cache entries for 2,199 draw calls.
The OSMesa context wrapper used in pyrender's key changed between calls.
Garbage collection and flushing GL did not release those retained programs.

Caching by shader files and defines inside each offscreen renderer reduced the
trace to four variants. Sharing geometry and appearance prototypes also allows
repeated bricks to keep independent poses without duplicate uploads. Ordering
equal-depth parts by object and part identity removes differences caused by
set iteration when comparing incremental and independent renders.

## Reproduction

Use an isolated Compose volume and a copy of the source tree. Submit
`set-010-cube-nouveau-house` with its project asset reference, default manual
style and indices 0 through 97 to the [preview API](../../contracts/api/README.md).
Request 640 × 480 at scale 1. Measure the POST separately from PNG downloads.
Repeat unchanged, then request only index 97 at 320 × 240. Inspect worker logs
for task ranges and process high-water marks.

| Measurement | Result |
| --- | --- |
| Cold request with two render workers | 98 ready in 39.86 s |
| Assembly | 1 task, 1.99 s, 79 MiB peak |
| Rendering | 13 batches, up to 8 steps, 492 MiB highest process peak |
| Repeat | 98 cache hits in 0.04 s |
| Different resolution | 1 render task, 2.83 s, no new preparation |
| Encoding | 0 tasks |

All 98 decoded RGBA images matched independent renders of the same declarative
requests using fresh scenes. In a separate recovery test a render container was
restarted during an eight-step batch. All eight images were returned in 36.47 s
including the heartbeat timeout. The repeat returned eight cache hits.

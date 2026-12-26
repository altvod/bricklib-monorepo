# Arrangement animations

**Design draft for review.** This describes proposed behavior. The YAML examples are illustrative and are
not accepted by the current loader. Section 1 records the core requirements. The remaining sections
give a concrete proposal for meeting them. Section 12 lists decisions still requiring agreement.

## 1. Scope and invariants

An **arrangement** describes where the bricks are at rest. A **transition** describes how they move
between two arrangements. An **arrangement animation** is one video clip containing an ordered sequence
of arrangements. A **transition style** supplies reusable motion settings.

- A clip contains at least two arrangements. Each consecutive pair defines one transition.
- An arrangement can come from a saved Composition, a manual or an empty scene. Empty is allowed only
  at either or both outer ends and cannot have other components. At least one arrangement has bricks.
- Resolve an intermediate arrangement once. Every brick must finish arriving, leaving or settling
  before the next transition starts. A hold is optional.
- A manual can supply placement, scheduling and enactment paths independently. At most one endpoint
  controls the schedule. Both endpoints may supply motion paths.
- Manual scheduling gives every subassembly its own uninterrupted rhythm. Schedule it backwards from
  its attachment. Never insert pauses to reproduce the interleaving of independent work in BAMS.
- Leftovers include bricks needed later as well as bricks used earlier. Support keeping, omitting,
  fading, flying away, collecting and rejecting unused bricks.
- Playback must be reproducible across worker ranges and reversible, including random paths and leftovers.

Use **Arrangement animation** in Studio and `type: arrangement` in a video. Reserve “transition” for
one movement between endpoints. Bricklib already uses it for camera and overlay effects. Use `empty`
for the null arrangement to avoid YAML null coercion. Keep `manual` for step-by-step instruction,
`composition` for static video layers and `hold` for holding the previous frame. A saved brick
Composition is a different asset from a video composition clip. Existing videos retain their behavior.

## 2. Authoring model

Store the initial arrangement and a nonempty ordered list of transitions, each owning its destination.
This represents each shared endpoint exactly once. Repeating an asset reference creates another
occurrence with its own placement and hold. It does not duplicate inventory.

```yaml
id: alternative-builds
canvas:
  aspect_ratio: "16:9"
clips:
  - type: arrangement
    inventory:
      type: automatic
      mode: conserved
    leftovers:
      type: scatter
      shared: true
      seed: 42
      placement:
        offset_mm: [-300, 0, 0]
    camera:
      framing:
        mode: static-scene
        margin_ratio: 0.1
    initial:
      type: manual
      manual: racing-car
      hold_seconds: 1
    transitions:
      - style: curved-transformation
        scheduling: destination
        destination:
          type: manual
          manual: helicopter
          hold_seconds: 2
      - style: curved-transformation
        scheduling: source
        destination:
          type: manual
          manual: speedboat
          hold_seconds: 1
```

The car starts beside a pile containing, among other pieces, the future helicopter blades. The first
transition follows helicopter assembly order. The second follows helicopter disassembly order.
The wheels may stay in the pile throughout the second transition. No brick is shown twice.

A minimal reversible explosion uses the same clip type.

```yaml
clips:
  - type: arrangement
    initial:
      type: empty
    transitions:
      - style: explosion
        scheduling: simultaneous
        destination:
          type: manual
          manual: racing-car
          hold_seconds: 1
```

Reverse playback of that clip holds the car for one second and then disperses it. A separately authored
manual-to-empty transition can instead use its own motion settings.

| Owner | Settings |
| --- | --- |
| Video and export profile | Existing canvas, frame rate, resolution and encoding rules |
| Clip | Inventory, default leftover layout, camera, environment, seed, playback, background and layers |
| Arrangement | Asset, selected group, placement, leftover override, hold and optional camera key |
| Transition | Destination, style, scheduling authority, matching and motion overrides |
| Transition style | Reusable timing, paths, appearance, rotation, repetition and entry/exit defaults |

Proposed precedence is explicit transition override, selected style, built-in default. Arrangement
overrides replace the clip's leftover layout as a unit. Empty ignores inherited leftovers and rejects
explicit ones. Keep asset references on the clip or its entries. Use a separate `transition-styles/`
asset family so step-specific controls do not leak into arrangement animation.

## 3. Resolving arrangements and placement

**Composition.** Read instance IDs, materialized brick IDs and rigid poses from the saved asset.
Ignore saved views and output settings unless explicitly selected. A [manual exported as a Composition](../public/reference/studio.md)
retains placements but loses construction history. Use a manual directly to retain scheduling and enactments.

**Manual.** Execute and validate the complete [BAMS manual](../../contracts/bams/README.md).
Use placed instances in the selected completed group. Exclude buffered allocations. Capture construction
history before merges erase group boundaries. Retain the source history as it existed at each repeat,
including nested copies. Respect final rotations. Suppress instructional pauses, labels, buffer popups,
step cuts, emphasis changes and standalone rotation actions. No step ranges or tag filtering initially.

When several groups remain, allow explicit group selection as in manual export. Proposed alternative
`all` lays them out side by side with a configurable gap and synchronizes their completion. Do not
silently stack coincident copies. The [bundled example](../../examples/basic/project/manuals/three-block-line.bams)
ends with two unattached copies and must exercise this case.

**Placement.** Preserve authored coordinates by default. Allow an optional rotation around the component
origin followed by a scene-space `offset_mm` vector. Support floor alignment and automatic adjacent
placement relative to another occurrence, with a gap in millimetres. Compute separation from transformed
bounds, including brick extents. For screen-relative left/right use the initial view axes. Resolve all
placements before flight planning, reject circular dependencies and never recalculate offsets as bricks
leave. Do not modify the source assets. Separation of endpoints does not guarantee clear flight paths.

**Combinations.** Initially allow one primary manual or Composition plus one optional leftover layout.
Keep component identity and placement separate internally. Defer arbitrary mixtures until scheduling
authority, allocation priority and independent timing for several manuals have been specified.

## 4. Inventory, identity and leftovers

Resolve all primary arrangements before generating the opening frame. Count by materialized brick ID,
without substituting similar geometry or another color. Combine set aliases referring to the same
materialized brick. For future combinations, sum simultaneous component demands before taking maxima.

For each brick kind `b`, let `P[i,b]` be primary demand at occurrence `i`. Automatic inventory is
`I[b] = max_i P[i,b]`. At every nonempty occurrence, `L[i,b] = I[b] - P[i,b]` is leftover stock.
This resembles the [set calculator](../public/reference/studio.md), with one important difference.
Count placed bricks only, whereas the calculator also counts allocations still in the buffer.

| Materialized brick | Car | Helicopter | Boat | Automatic inventory |
| --- | ---: | ---: | ---: | ---: |
| Red block | 20 | 15 | 25 | 25 |
| Wheel | 4 | 0 | 0 | 4 |
| Rotor blade | 0 | 4 | 0 | 4 |
| Connector | 10 | 12 | 8 | 12 |
| Primary total | 34 | 31 | 33 | 45 available |
| Leftover total | 11 | 14 | 12 | |

Alternatively use a set's regular quantities, optionally including inventory **extras**, or the exact
counts in a saved Composition. Reject an explicit inventory shortfall with occurrence, brick ID,
required and available counts. Flying a hidden brick into view cannot repair an actual stock shortage.
An inventory Composition supplies counts only unless also chosen for placement.

Assign persistent clip-local identities to physical copies. Asset instance IDs identify placements
within their own source. Identical strings in unrelated manuals do not prove correspondence. Match
one-to-one within each brick kind after placement. Prefer unchanged poses, then minimal total travel
distance, with stable identity tie breaks. Include visible leftovers in the available pool. Assign
remaining identities to hidden slots. Offer seeded random matching as an alternative. Reuse matching
when reversing. Global optimization over several transitions and explicit user mappings can wait.

### Leftover layouts

| Layout | Meaning |
| --- | --- |
| `hidden` | Available stock with no visible pose. Can enter later. |
| `keep` | Retain a previous visible pose. Require an explicit fallback for any brick with no prior pose. |
| `scatter` | Generate resting placements from inventory and seed. Allow shared or independent layouts. |
| `composition` | Match leftover stock to supplied placements. Validate quantities by brick kind. |

A shared layout assigns a permanent resting position to each physical brick. A brick unused at both
endpoints stays still if the pose is unchanged. For stacked scattering, removing supporting bricks can
leave floating pieces. Prefer a single layer for shared positions. Independent piles can settle compactly
but may move bricks unused at both ends. Persist or cache generated poses for the entire plan.

In **conserved** mode every physical brick must be visible at each nonempty endpoint. Empty endpoints
are exempt. In **flexible** mode some stock can remain hidden. Neither mode creates extra physical copies.
Proposed default is flexible with hidden leftovers, preserving the requested primary models. Offer
conserved with shared scatter as a preset for alternative builds.

## 5. Reconciling unused and missing bricks

Resolve layout choices before generating motion. Compare visibility for each persistent identity.

| Source → destination | Result |
| --- | --- |
| Visible → visible | Move once between the two poses, or stay still. |
| Visible → hidden | Apply the exit policy. |
| Hidden → visible | Apply the entrance policy. |
| Hidden → hidden | No rendered object or trajectory. |

Expose all six unused-brick choices in Studio, with their actual scope made clear.

| Choice | Effect |
| --- | --- |
| Keep | Place the unused brick at its current pose in the destination leftovers. |
| Omit | Filter it out of the source before that arrangement is reached. |
| Fade | Hide it at destination and reduce opacity over the configured interval. |
| Fly away | Hide it at destination after a flight out of view, optionally fading. |
| Collect | Move it into destination leftovers using scattering or a supplied Composition. |
| Error | Reject surplus visible source bricks without an assigned destination. |

Keep and collect are destination layout choices. Omit is a source filter. Fade and fly-away are
transition choices. Reject conflicting instructions rather than choosing an invisible precedence.
Omit is straightforward for an initial pile. At an intermediate endpoint, require an explicit shared
filter, recalculate the preceding transition too and reject it if completeness or conservation would
be broken. An instantaneous disappearance after arrival is an exit effect, distinct from omission.

For an incoming brick with no visible source, allow error, fly-in or in-place materialization. A supplied
reserve Composition can instead provide visible source leftovers. For empty endpoints, use the chosen
entrance or exit effect for all visible bricks. Reject an incompatible strict mismatch policy.
For movements outside the controlling manual's schedule, support start, distributed and end timing.
Default to deterministic distribution across the main motion interval. If there are no scheduled
movements, use one flight interval. Include every such movement in the completion barrier.

## 6. Scheduling

| Authority | Rule |
| --- | --- |
| `destination` | Use the destination manual's attachment times as arrivals. |
| `source` | Reverse the source manual's construction schedule to obtain departures. |
| `simultaneous` | Move all participating bricks together. |
| `sequential` | Stagger by a chosen order, independent of BAMS. |

Proposed automatic choice is destination manual first, then source manual, otherwise simultaneous.
Reject an explicit manual authority if that endpoint is not a manual. Either manual may supply
departure or approach information regardless of authority. Sequential order may use a stable seeded
shuffle, projection on a vector or distance from a point in source or destination coordinates.
Use stable ties. This mode does not replay BAMS switches.

### Attachment-driven timing

Let `d` be the positive duration of one flight, `s` the nonnegative delay between local connections
and `l` the lead between the last internal connection and attachment to the parent. Default `l = s`.
For a group attached at time `T` with `n` direct connections, number them from 1 to `n`.

```text
arrival(k) = T - l - (n - k) × s
start(k)   = arrival(k) - d
```

Choose the root's last arrival as provisional time zero, with no parent lead. Recurse into each child
using its attachment time as T. Shift all times together so the earliest flight starts at zero.
Negative provisional times are expected. Never clamp early children individually. Duration is the
span of all motion, not a sum over all bricks. A simple chain of N arrivals takes d + (N − 1) × s.

- One rigid attachment counts once, including multiple port pairs. Collapse an enactment and its
  continuations into a single path. Preserve independent motions explicitly intended to land together
  as one local time slot. Merely sharing a BAMS step does not imply simultaneous arrival.
- Allocation, repetition, assertions and switching groups consume no slots. A root brick with no
  attachment needs a defined entrance. Proposed default is to arrive one delay before its first
  child, or take one flight if alone. A child group's anchor rides its group attachment.
- Recreate each repeated copy's internal schedule at its own attachment time. Parallelism follows
  from overlap. Do not start every copy at the original's creation time. Optionally treat additional
  copies as preassembled rigid units when their initial poses permit it.
- A zero lead finishes the group as it docks. A lead equal to flight duration completes it before
  docking motion starts. With zero delay, require zero lead for simultaneous completion.
- A long subassembly may start before its parent. Do not pause another branch to accommodate it.
  A future target-duration option could scale the schedule uniformly. Do not accept conflicting
  timing controls.

Example with two wheels, `d = 1.5` seconds and `s = l = 0.5` seconds. Times below are relative to
the first attachment and can be shifted together.

| Event | Front wheel | Rear wheel |
| --- | ---: | ---: |
| Tire attaches to hub | −1.0 s | 1.0 s |
| Cover attaches | −0.5 s | 1.5 s |
| Wheel attaches to chassis | 0.0 s | 2.0 s |

Each wheel builds during its approach. Chassis connections continue every 0.5 seconds even while both
wheels are moving. A disassembly reverses this behavior.

## 7. Trajectories and visibility

The example style below is reusable across different arrangements.

```yaml
id: curved-transformation
timing:
  duration_seconds: 1.5
  delay_seconds: 0.08
  easing: ease-in-out
trajectory:
  departure:
    mode: direction
  path:
    type: curved
    curvature_ratio: 0.3
  approach:
    mode: direction
  reference_frame: subassembly
repetition:
  mode: independent
incoming_bricks:
  mode: fly-in
  appearance:
    type: fade
    start_ratio: 0
    end_ratio: 0.25
outgoing_bricks:
  mode: fly-away
seed: 42
```

1. **Endpoints.** A visible brick stays at its exact source pose until departure and reaches its
   exact destination pose on arrival. For missing visible endpoints use a generated position outside
   the frame, a specified offset or in-place appearance. For outside-frame motion, clear the whole
   projected brick, including any rotation. Optionally allow early arrivals to start in frame.
2. **Departure and approach.** Independently select `full`, `direction` or `none`. Full reverses the
   source enactment or follows the destination enactment, including rotations and intermediate stages.
   Direction preserves a tangent over a configurable distance. For absent or purely rotational paths,
   fall back to a port axis, then a deterministic outward direction. A Composition has no enactments.
   Proposed strict full mode rejects missing paths. Preserve exact endpoints even on short flights.
3. **Free flight.** Join the constrained segments with a straight line, smooth seeded curve or spiral.
   Expose curvature and variation for curves, radius, turns and handedness for spirals. Match endpoint
   tangents where feasible. Interpolate orientation continuously. Extra spin must settle at the target
   orientation. Fit segments inside one flight duration. No collision-free or physically valid extraction
   guarantee is implied.
4. **Reference frame.** In `subassembly` mode, compose local motion with the controlling group's moving
   pose. Once connected, follow the parent rigidly. For a fixed source pile, calculate local starting
   poses at actual departure so waiting pieces never drift with the parent. In `final` mode target the
   assembled placement independently. The nonscheduling manual supplies fixed endpoint geometry.
5. **Appearance.** Use visible, instant or fade effects. Define start and end ratios in [0, 1] of
   individual flight time. Require increasing ratios for a fade and one threshold for instant changes.
   Multiply intrinsic opacity. Use existing linear, ease-in, ease-out and ease-in-out curves.
   Visible-to-visible transfers stay visible by default. In-place fade gives pure materialization.

Two visible endpoints can constrain the same group differently. If an assembled copy starts as loose
pieces, a rigid flight cannot preserve those source poses. Reject that combination or require independent
construction. Never teleport a loose set of bricks into an assembled copy.

## 8. Presentation, boundaries and reversal

- Default to one fixed view of all visible endpoint bounds, including leftovers, with a margin.
  For empty-to-model animations this fits the completed model. Offer a specific model fit and a
  dynamic fit of settled geometry with smoothing, minimum bounds and a fallback for empty frames.
  Exclude generated offscreen origins from fitting to avoid camera feedback. Keep the floor fixed.
- For adjacent views ensure the camera has one state at the shared boundary. Per-arrangement keys and
  interpolation are a natural extension. Existing [video camera interpolation](../public/reference/video.md)
  supports resolved orthographic frames only.
- Distinguish camera orbit, whole-model rotation and individual spin. Specify pivot, axis, turns or
  angle, progress range and easing. A tornado preset can combine spiral paths, spin and decelerating
  rotation. Account for swept bounds when framing. Any residual rotation must be represented in the
  shared endpoint pose or camera key.
- Holds are nonnegative seconds at a completed endpoint. Zero adds no authored pause. Guarantee one
  exact sample of every endpoint, shared once between adjacent transitions. Proposed export rule for
  duration D and rate F is max(1, ceil(D × F)) frame intervals, sampling normalized time inclusively.
  Quantize holds separately. Count a shared endpoint once and report rounding in the duration preview.
  Do not move clip overlays or following clips out of sync.
  For example, two one-second transitions at 30 fps would use samples 0 through 60, with the shared
  state at 30. That takes 61 frames. The [existing sampler](../../src/python/libs/video/src/bricklib_video/frames.py)
  allocates 60 frames for two seconds. Either budget the extra frame in the resolved clip duration
  or compress motion into 59 intervals. Budgeting the frame is the proposed default.
- Exact reverse playback traverses the resolved plan backwards, including holds, camera, easing,
  visibility, leftovers and seeds. At fixed export rate reverse the sample order. Re-authoring reversed
  arrangements with automatic scheduling is a different operation and may yield different motion.
  Resolve `keep` and matching before reversal.

## 9. Planning and integration boundaries

1. Resolve project references and drafts, validate manuals and capture construction histories.
2. Resolve primary demands, inventory, explicit filters and stable shared layouts for the whole clip.
3. Reconcile physical identities and poses jointly at each endpoint. Resolve dependent placements in
   order, including `keep`. Reject cyclic dependencies. Freeze one shared state per occurrence.
4. Plan each transition's timing, paths, visibility and camera. Align the timeline to the export rate.
5. Sample arbitrary frames from immutable plans and combine with existing video layers and encoding.

Keep project resolution in workspace/application and renderer-independent planning in video.
Reuse [assembly geometry](../../contracts/assembly/README.md), scene conversion, rendering sessions,
[frame-range workers](../../contracts/tasks/README.md) and existing encoding. Avoid replaying an entire
manual per frame or storing a full scene per frame. Share a versioned plan across worker ranges.
Use stable seeds per occurrence, transition and physical identity, independent of worker order,
retries and frame rate. Invalidate cached plans on relevant source, model, style or sampling changes.
Precompute scattering once. Report unavailable scattering support before rendering.

## 10. Studio and diagnostics

Present an ordered storyboard with a visible arrangement between adjacent transition controls.
Show derived scheduling authority, inventory counts, source and destination previews, effective duration
and holds. Allow scrubbing across the exact boundary. Show only applicable controls. Explain invalid
combinations when an asset or order changes. Reordering must preserve or explicitly reassign incoming
styles. Support draft preview, save and reload, reference updates, CLI and saved/draft exports.

Before rendering, show per-kind required, available, primary, leftover, hidden, incoming and outgoing
counts. Identify the occurrence and brick on errors. Distinguish missing inventory, missing placements,
missing enactments and unsupported settings. Warn about possible floating pieces, clipping and fallback
directions. Include transition styles in asset identity and reference rewriting.

## 11. Acceptance scenarios for implementation

| Scenario | Expected observation |
| --- | --- |
| Empty → manual → empty | No inventory duplicate, completed model sampled even with zero hold |
| Empty in the middle, consecutive empties or one arrangement | Rejected before rendering |
| Pile → manual with moving groups | Waiting bricks remain stationary, attached bricks follow their groups |
| Manual A → B with two enactments | One scheduling authority, both endpoint motions respected |
| Two Compositions, no manuals | Seeded sequential and simultaneous schedules both work |
| Interleaved BAMS, nested repeats and late copies | Local cadence uninterrupted, late copy starts later |
| Zero delay | All scheduled attachments complete together |
| Car → helicopter → boat | Opening blades, persistent wheels and 11/14/12 leftover counts |
| Explicit inventory shortage | Diagnostic names the deficient kind and occurrence |
| All six unused policies | Correct endpoint visibility, no discontinuity at intermediate states |
| Nonintegral duration, zero hold, chunk boundary | Shared endpoint appears exactly once, no early departures |
| Reverse playback and retry with different chunking | Identical poses and visibility in reverse order, stable seeds |
| Saved video and unsaved draft | Equivalent plans for equivalent content, legacy manual clips unchanged |

## 12. Outstanding decisions

The recommendations below are proposed defaults, pending review.

| Decision or inconsistency | Recommendation |
| --- | --- |
| Can an intermediate manual be visibly incomplete under omit? | Allow filters on Compositions initially. Reject omission from a complete manual. Use an instant exit if disappearance is intended. |
| Does conserved inventory require visibility throughout motion? | Require visible endpoints and continuous visible transfers between nonempty arrangements. Permit fades only at empty boundaries in this mode. |
| What if keep has no preceding pose? | Require an explicit fallback such as scatter or hidden. An opening reserve cannot inherit future coordinates implicitly. |
| How should automatic inventory handle filters? | Apply explicit primary filters before maxima. A transition that would alter an already resolved demand must be expressed as a source filter. Reject circular filters. |
| Which brick copies return when a saved layout recurs? | Guarantee the same spatial result. Require explicit identity mapping only if a future feature needs exact physical correspondence. |
| How should simultaneous continuation and root timing work? | Group only motions completing together in an explicit continuation. Use the root rule in section 6. Confirm whether the initial anchor should instead be present from frame one. |
| Multiple final groups and combined arrangements | Ask for a group or explicit automatic layout. Defer arbitrary mixtures. |
| Full enactments at both ends of a short flight | Preserve authored paths and compress time. Reject incompatible strict requests. Decide segment weighting and fallback thresholds after visual trials. |
| Stable piles versus gravity | Default to shared single-layer placement. Offer independent settled piles. Confirm the layout and floor behavior in visual trials. |
| Frame accuracy versus exact requested duration | Favor endpoint samples. Verify quantization against the existing timeline sampler and expose the rounded duration. |
| How much to expose initially? | Keep all six policies. Prioritize shared-state continuity, scheduling, inventory and matching before advanced curves, camera keys and combined arrangements. |

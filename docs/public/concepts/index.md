# From model to instructions

A **project** selects libraries and owns manuals, sets, styles, documents and videos.
An **asset library** supplies reusable definitions. An asset belongs to a project
or a library. Its owner, kind and ID identify it. A set can contain a manual
without becoming its owner. Moving a file preserves its ID.

| Concept | Example in the basic library | Role |
| --- | --- | --- |
| Model | `block.3mf` | Mesh and model parts |
| Brick geometry | `brick-01` | Model placement and named connections |
| Materialized brick | `brick-01-default` | Geometry with material assignments |
| Brick instance | `first_connection_parts.left_block` | One allocated occurrence in the manual |

**Formulas** produce dimensions and angles from literals and variables.
For example, `[block_size] / 2` resolves to 10 mm in this library. A frame defines
an origin, direction and reference direction. A transformation places a local
frame into another coordinate system. [Connections](connections.md) use those
frames to constrain placement.

**Assembly state** records instances, their placements, connection occupancy and
subassembly membership. A subassembly moves its placed members together. In a
BAMS manual, allocations make parts available in a buffer. Successive steps build
the assembly, and enactments can show intermediate motion.

A **scene preset** selects reusable viewing and lighting settings. A render request
adds the current target, framing and output dimensions. A **manual style** controls
step presentation. Compilation stores reusable step images and a manifest.

A **document** lays out text, images and manual content on a page format.
An export profile controls the output format. A **video** composes clips on a
timeline. Its manual clips use assembly motion and an animation style to generate
frames, which an encoder turns into a file or image sequence.

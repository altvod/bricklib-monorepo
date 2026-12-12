# How connections place bricks

Follow the [block socket](../../../examples/basic/asset-library/connection-ports/block-socket.yaml)
and [connector half](../../../examples/basic/asset-library/connection-ports/connector-half.yaml)
in the basic library.

```text
block geometry → right → block-socket   accepts keyed-star-8
connector      → bottom → connector-half provides keyed-star-8
```

The geometry supplies a name and a placement for each port. Each side declares
a compatible primitive and a local frame. The socket in this example points down
its local Z axis, the connector points up, and both use X as the reference direction.
The brick geometry can rotate the entire port. Interpret those vectors in their
local frames before reasoning about world placement.

The primitive [keyed-star-8](../../../examples/basic/asset-library/connection-primitives/keyed-star-8.yaml)
has eight indexed orientations. A full turn divided by eight gives 45° per index.
After aligning the frames and accounting for offsets, index 1 adds 45° and index 4
adds 180°. Index 8 is outside the allowed range. A continuous primitive takes
an angle instead.

## Read the first three steps

The [complete manual](../../../examples/basic/project/manuals/three-block-line.bams)
allocates a block and connector, starts a subassembly, then calls

```bams
enactment = enact(
    first_connection_parts.left_block@right,
    first_connection_parts.first_connector@bottom,
)
```

The provider's enactment specifies a translation of `[block_size]` along its
local Z axis. The first step displays that offset. The next step calls
`continue_enactment(first_connection.enactment)` to advance to the joined pose.
Use `connect` when the final placement should be shown immediately.

For several simultaneous connections the first match constrains the moving
subassembly. All other pairs must be compatible with that same rigid motion.
If a connection fails, check primitive roles, local reference directions,
rotation symmetry, occupancy and whether the two groups are already joined.
See [multi-connections](../reference/bams.md#multi-connections).

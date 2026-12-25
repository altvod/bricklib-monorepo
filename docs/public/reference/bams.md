# BAMS Manual Scripts

BAMS means "Bricklib assembly manual script". A `.bams` file describes an
assembly manual as a sequence of steps. Each step allocates bricks, starts or
continues assemblies, connects ports, and chooses what should be shown for that
step.

In Studio, **New manual** starts with just an ID, for example `id = $$my-guide`.
You can save and reopen it before adding steps. Add at least one step to run it.
Use **Copy manual** to start with another manual’s steps.

This page is about writing scripts. Internal processing details live in
[Architecture](../../internal/architecture/index.md).

See also:

- [Project configuration](project-configuration.md)
- [Manual style configuration](manual-configuration.md)
- [Formula syntax](formula.md)
- [Rendering concepts](rendering.md)
- [Command-line interface](cli.md)

## File Extension

Manual scripts use the `.bams` extension:

```text
examples/basic/project/manuals/three-block-line.bams
```

## Steps

A script must declare its manual ID as the first meaningful statement. The ID is
read from the script content, not from the file name:

```bams
id = $$three-block-line
```

After the ID declaration, a script is made of one or more `step` blocks.

Named steps can be referenced by later steps:

```bams
parts = step {
    block = allocate($$brick-01-default)
}

subassembly_step = step {
    subassembly = new_subassembly(parts.block)
}
```

Anonymous steps are allowed, but they cannot be referenced by name. Use a named
step when later steps need access to values assigned inside it.

```bams
step {
    block = allocate($$brick-01-default)
}
```

## Statements

Step bodies contain assignments or expression statements.

```bams
block = allocate($$brick-01-default)
assert_exhausted()
```

Statements may be separated by newlines or semicolons:

```bams
step {
    block = allocate($$brick-01-default); assert_exhausted()
}
```

Comments start with `#` and continue to the end of the line:

```bams
# Stage the first two parts.
parts = step {
    block = allocate($$brick-01-default)
}
```

## Values

### Brick References

Project-level materialized brick references use `$$`:

```bams
block = allocate($$brick-01-default)
connector = allocate($$brick-02-default)
```

The value after `$$` is a materialized brick ID from a linked asset library. If
more than one linked library contains the same ID, qualify the reference with the
project-local library reference:

```bams
block = allocate($$example.brick-01-default)
```

Set-local manuals can use `$alias` for aliases declared in the set's `set.yaml`:

```bams
block = allocate($block)
connector = allocate($connector)
```

In mixed reference mode, another set's alias can be referenced as `$set-id.alias`:

```bams
block = allocate($set-001.block)
```

User-defined IDs and aliases cannot contain dots. Dots are reserved for
qualified references.

### Formulas

Double-quoted strings are formulas. They use the same syntax described in
[Formula syntax](formula.md).

```bams
move = translate(dx="0", dy="0", dz="[block_size]")
turn = rotate(
    axis=axis(
        origin=point("0", "0", "0"),
        direction=direction("0", "0", "1"),
    ),
    angle="45 deg",
)
```

Formula variables still use bracket syntax, for example `[block_size]`.

### Strings

Single-quoted strings are plain text values used by BAMS functions that need
metadata rather than formulas.

```bams
step {
    tag('full_page')
    tag('important')
}
```

Manual step tags are attached to the current step. They are separate from
asset-level tags and do not participate in asset tag clouds, asset filtering, or
asset metadata editing.

### Integers

Integers are used for counts, indexes, and discrete rotations:

```bams
blocks = allocate($$brick-01-default, 3)
turn = discrete_rotation(1)
```

## Scope

Variables assigned inside a step are local to that step.

```bams
parts = step {
    block = allocate($$brick-01-default)
}
```

The same local variable name may be reused in later steps. Local names are not
persistent brick or subassembly identities; generated runtime IDs remain unique
across the whole manual.

Later steps can access variables captured by a named step using attribute access.

Top-level assignments create global values. They are evaluated in document order
and can use value-producing helpers such as `point(...)`, `direction(...)`,
`distance(...)`, `axis(...)`, `translate(...)`, and pure `rotate(...)` calls.
They cannot call action-producing functions such as `allocate(...)`,
`connect(...)`, `repeat(...)`, or `tag(...)`:

```bams
origin = point("0", "0", "0")
z_axis = axis(origin=origin, direction=direction("0", "0", "1"))
original_subassembly = subassembly_step.original_subassembly
```

Subassemblies can assign persistent local values to their bricks and reusable
geometry:

```bams
original_subassembly {
    block = allocation_step.block
    connector = allocation_step.connector
    origin = point("0", "0", "0")
    z_axis = axis(origin=origin, direction=direction("0", "0", "1"))
}
```

The stored values remain accessible through the subassembly handle after that
subassembly is merged into another one. Brick values are remapped when a
subassembly is repeated. A merged subassembly can still be used for brick
references, but it cannot be passed to `repeat()`.

```bams
subassembly_step = step {
    subassembly = new_subassembly(parts.block)
}
```

Named steps themselves become globally available after they finish. A step cannot
reference a future step.

## Special Variables

Two built-in dotted variables are available:

- `.steps`: the sequence of completed steps.
- `.last`: the most recently placed brick.

Examples:

```bams
previous = .steps[-1]
latest_brick = .last
```

`.last` is only available after at least one brick has been placed in an
assembly.

## Sequences And Indexing

Allocating with a count returns a brick sequence:

```bams
parts = step {
    blocks = allocate($$brick-01-default, 3)
}
```

Sequences can be indexed:

```bams
first_block = parts.blocks[0]
last_block = parts.blocks[-1]
```

Use `iter(sequence)` to create a consumable iterator over a sequence, then use
`next(iterator_variable)` to consume values from that iterator. This works with
all sequence types, including brick, port, connection, enactment, subassembly,
step, and rotation sequences. Iterators can be created and consumed anywhere
BAMS expressions are allowed, including global assignments, steps, subassembly
bindings, and multi-connection blocks:

```bams
line = step {
    blocks = parts.blocks
    blocks_it = iter(blocks)
    first = next(blocks_it)
    second = next(blocks_it)
}
```

Sequences are reusable ordered values. Iterators are mutable consumable cursors.
Calling `next(iterator_variable)` advances the iterator variable in place.
Calling `iter(sequence)` creates a fresh iterator at the beginning of the
sequence, so previous-step sequences can be iterated again:

```bams
step {
    blocks_it = iter(.steps[-1].blocks)
    first = next(blocks_it)
}
```

`next(...)` expects an iterator variable name because it advances that variable's
cursor.

## Arrays

Array literals create ordered sequences from existing values. They may span
multiple lines and may include a trailing comma:

```bams
ports = [
    first_brick@top,
    second_brick@bottom,
]
```

Arrays must contain at least one item. Empty array literals are reserved for a
future version and are rejected for now.

Arrays must contain one kind of value. For example, an array of port references
creates a port sequence:

```bams
base_ports = [
    base_left@right,
    base_right@right,
]
```

Sequences of the same kind can be concatenated with `+`:

```bams
all_base_ports = [
    base_left@right,
    base_right@right,
] + extra_base_ports
```

## Collectors

Collectors are extendable typed sequences. They are useful when values are
discovered across multiple steps and need to be used together later.

Create a collector from one value or from an existing sequence:

```bams
sockets = collect(first_brick@right)
more_sockets = collect([second_brick@right, third_brick@right])
```

Append values with method-call syntax:

```bams
sockets.collect(next_brick@right)
sockets.collect(more_sockets.extract())
```

Extract a regular sequence with `extract()`:

```bams
base_ports = sockets.extract()
connect(base_ports, moving_ports)
```

Collectors hold one kind of value. Appending a sequence extends the collector
with that sequence's items; sequences are not stored as nested items. Mixed value
kinds are rejected.

## Port References

Ports are referenced with `@`:

```bams
block@right
connector@bottom
```

The port name must match a connection name in the brick geometry.

## Allocating Bricks

`allocate(brick_reference)` puts one brick into the step buffer and returns a
brick handle.

```bams
parts = step {
    block = allocate($$brick-01-default)
}
```

When an allocation is assigned to a variable, the variable name is used as a
readable generated-ID prefix only. For example, repeated `block = allocate(...)`
assignments produce distinct brick handles such as `block-1`, `block-2`, and so
on.

`allocate(brick_reference, count)` puts several bricks into the buffer and
returns a sequence.

```bams
parts = step {
    blocks = allocate($$brick-01-default, 3)
}
```

Current convention: allocate only the bricks that will be used in the immediately
following subassembly step. This keeps buffer images meaningful and makes
`assert_exhausted()` useful.

## Starting A Subassembly

`new_subassembly(brick)` consumes an allocated brick and starts a new subassembly.

```bams
parts = step {
    block = allocate($$brick-01-default)
}

start = step {
    subassembly = new_subassembly(parts.block)
}
```

As with brick allocations, assigning a subassembly to a variable uses that local
name as a readable generated-ID prefix only. Reusing `house = new_subassembly(...)`
in another step is valid and produces a distinct subassembly handle.

An optional transformation may place the initial brick:

```bams
start = step {
    subassembly = new_subassembly(
        parts.block,
        rotate(
            axis=axis(
                origin=point("0", "0", "0"),
                direction=direction("0", "0", "1"),
            ),
            angle="15 deg",
        ),
    )
}
```

## Rotating A Subassembly

`rotate(subassembly, axis=..., angle=...)` rotates a live subassembly around a
scene axis and returns the same subassembly handle.

```bams
y_axis = axis(
    origin=point("0", "0", "0"),
    direction=direction("0", "1", "0"),
)

step {
    rotate(subassembly, axis=y_axis, angle="60 deg")
}

step {
    rotate(subassembly, axis=y_axis, angle="-60 deg")
}
```

Only unmerged subassembly handles can be rotated. A subassembly that contains
bricks participating in active enacted motion cannot be rotated until that
motion completes.

## Connecting Bricks

`connect(base_port, moving_port)` connects the moving port to an already placed
base port. If the moving brick is still in the buffer, it is consumed and placed
as a single brick. If the moving brick already belongs to another subassembly,
that whole subassembly is moved into position and merged with the base
subassembly.

The function returns a connection result object with these properties:

- `.base`: the base brick
- `.moving`: the moving brick
- `.base_port`: the base port reference
- `.moving_port`: the moving port reference
- `.rotation`: the requested connection rotation, if one was provided

```bams
connector_parts = step {
    connector = allocate($$brick-02-default)
}

connector_step = step {
    connector = connect(parts.block@right, connector_parts.connector@bottom).moving
}
```

Use `.moving` when the placed moving brick should be referenced again:

```bams
block_parts = step {
    block = allocate($$brick-01-default)
}

next_step = step {
    block = connect(connector_step.connector@top, block_parts.block@left).moving
}
```

An optional rotation chooses how compatible ports are aligned.

For discrete symmetry, use an index:

```bams
block = connect(
    connector_step.connector@top,
    block_parts.block@left,
    discrete_rotation(4),
).moving
```

For continuous symmetry, use an angle:

```bams
pin = connect(
    base@socket,
    moving@pin,
    continuous_rotation("30 deg"),
).moving
```

`connect(...)` also accepts port sequences for multi-connections:

```bams
attachment = connect(
    [base_left@right, base_right@right],
    [moving_left@left, moving_right@left],
)
```

When either port argument is a sequence, both port arguments must be sequences
with the same length. The result is the same kind of aggregate result returned
by `multi_connect { ... }`. Array-form multi-connections follow the same
placement rules as `multi_connect`: all referenced base and moving ports must
belong to already placed subassemblies.

A scalar rotation argument applies to every pair. A rotation sequence can be
passed to choose per-pair rotations:

```bams
attachment = connect(
    base_ports,
    moving_ports,
    [discrete_rotation(1), discrete_rotation(2)],
)
```

## Enacted Connections

`enact(base_port, moving_port)` starts an explicit connection
enactment instead of immediately showing the final connected state. If the
moving brick is still in the buffer, it is consumed and placed at the initial
shown position for the enactment. If the moving brick already belongs to another
subassembly, that whole subassembly is moved through the enactment and
merged with the base subassembly.

Without an `enactment` selector, the first enactment configured on the provider
port is used. If that port has no enactments, the first enactment on a different
acceptor port type is used instead.

Use `enactment = 'name'` to select a named connection enactment from the
participating ports. Named selection checks the provider port first, then a
different acceptor port type:

```bams
enact(parts.block@right, connector_parts.connector@bottom, enactment = 'slide-in')
```

```bams
connector_parts = step {
    connector = allocate($$brick-02-default)
}

start_connection = step {
    enactment = enact(parts.block@right, connector_parts.connector@bottom)
}
```

`continue_enactment(enactment)` advances the enactment.

```bams
finish_connection = step {
    continue_enactment(start_connection.enactment)
}
```

The optional second argument advances more than one enactment step:

```bams
continue_enactment(start_connection.enactment, 2)
```

Use `continue_all_enactments()` to continue every active enactment by one
stage. You can leave the enactments unnamed.

```bams
insert_pins = step {
    enact(parts.block@left, parts.left_pin@bottom)
    enact(parts.block@right, parts.right_pin@bottom)
}

finish_pins = step {
    continue_all_enactments()
}
```

The call takes no arguments and returns no value. It requires at least one active
enactment, and all must belong to one subassembly. Each grouped enactment counts
once. In video the motions play together. Completed enactments drop out, so
repeat the call in later steps while stages remain. For separate subassemblies
or individual timing, name the enactments and use `continue_enactment`.
Finish all enactments before full validation or export. You can preview a draft
while motions are pending.

Most current example enactments have one configured transformation, so one
continuation reaches the final connected state.

Multiple independent enactments may be active at the same time. While an
enactment is active, later actions may allocate bricks, start independent
subassemblies, and start other enactments, but they cannot use an actively
moving brick as a connection base or move/copy a subassembly that contains an
actively moving brick.

The enactment result exposes the same connection properties as `connect`:
`.base`, `.moving`, `.base_port`, `.moving_port`, and `.rotation`.

`enact(...)` accepts port sequences in the same way as `connect(...)`, creating
one grouped active enactment:

```bams
movement = enact(
    [base_left@right, base_right@right],
    [moving_left@left, moving_right@left],
    enactment = 'slide-in',
)
```

The returned value is the same kind of aggregate result returned by
`multi_enact { ... }` and can be passed to `continue_enactment(...)`.

## Multi-Connections

`multi_connect { ... }` groups multiple `connect(...)` calls into one
subassembly-to-subassembly connection. The first inner `connect(...)` determines
the placement. The remaining inner connections are validated against that
placement, and all connection pairs are recorded together.

```bams
attach = step {
    attachment = multi_connect {
        left = connect(base_left@right, moving_left@left)
        right = connect(base_right@right, moving_right@left)
    }
}
```

The result object exposes:

- `.items`: connection result objects in declaration order
- `.base`: base bricks in declaration order
- `.moving`: moving bricks in declaration order
- `.base_port`: base port references in declaration order
- `.moving_port`: moving port references in declaration order
- `.rotation`: connection rotations in declaration order
- named local results, such as `.left` and `.right`

Names assigned inside a `multi_connect` block are local to the returned result
object. They do not become step-local variables directly. The names `items`,
`base`, `moving`, `base_port`, `moving_port`, and `rotation` are reserved inside
the block.

```bams
next = step {
    next_part = connect(attach.attachment.left.moving@top, cap@bottom).moving
    same_part = attach.attachment.items[0].moving
}
```

When a `multi_connect { ... }` or `multi_enact { ... }` expression is followed
by another statement in the same block, put a semicolon after the closing brace.

## Multi-Enactments

`multi_enact { ... }` groups multiple `enact(...)` calls into one active
enactment. The first inner `enact(...)` determines placement and enactment
motion. The returned multi-enactment can be advanced with
`continue_enactment(...)`.

```bams
start = step {
    movement = multi_enact {
        left = enact(base_left@right, moving_left@left)
        right = enact(base_right@right, moving_right@left)
    }
}

finish = step {
    continue_enactment(start.movement)
}
```

The multi-enactment result exposes the same aggregate properties as
`multi_connect`: `.items`, `.base`, `.moving`, `.base_port`, `.moving_port`,
`.rotation`, and named local results. Its local names use the same reserved-name
rules.

## Buffer Checks

`assert_exhausted()` validates that no allocated bricks remain in the live
buffer.

```bams
finish = step {
    continue_enactment(top_attachment.enactment)
    assert_exhausted()
}
```

`exhausted()` is an alias.

## Transformations

BAMS can build transformation values for `new_subassembly`.

```bams
move_up = translate(dx="0", dy="0", dz="[block_size]")

turn = rotate(
    axis=axis(
        origin=point("0", "0", "0"),
        direction=direction("0", "0", "1"),
    ),
    angle="45 deg",
)

combined = compose(move_up, turn)
```

Supported helpers:

- `point(x, y, z)` or `point(x=..., y=..., z=...)`
- `direction(dx, dy, dz)` or `direction(dx=..., dy=..., dz=...)`
- `distance(dx, dy, dz)` or `distance(dx=..., dy=..., dz=...)`
- `axis(origin, direction)` or `axis(origin=..., direction=...)`
- `translate(distance)` or `translate(dx=..., dy=..., dz=...)`
- `rotate(axis, angle)` or `rotate(axis=..., angle=...)`
- `compose(...)` / `transform(...)`
- `identity_transform()` / `identity_transformation()`

Directions are unitless orientation values. Distances are dimensional offsets.

## Repeating Subassemblies

`repeat(subassembly)` creates one copy and returns its subassembly handle.
`repeat(subassembly, count)` creates `count` copies and returns an indexable
sequence of subassembly handles. The count does not include the original.

```bams
single = step {
    copy = repeat(original_subassembly)
}

multiple = step {
    copies = repeat(original_subassembly, 3)
}

step {
    connect(single.copy.block@left, multiple.copies[0].connector@top)
}
```

The count must be positive. Copies inherit the source subassembly's local brick
names. An active copy can itself be repeated; a copy that has been merged into
another subassembly cannot.

## Complete Example

This is a compact version of the example manual. It stages only the bricks that
will be used in the following step.

```bams
first_connection_parts = step {
    left_block = allocate($$brick-01-default)
    first_connector = allocate($$brick-02-default)
}

first_connection = step {
    subassembly = new_subassembly(first_connection_parts.left_block)
    enactment = enact(
        first_connection_parts.left_block@right,
        first_connection_parts.first_connector@bottom,
    )
}

first_connection_finished = step {
    continue_enactment(first_connection.enactment)
}

line_parts = step {
    middle_block = allocate($$brick-01-default)
    second_connector = allocate($$brick-02-default)
    right_block = allocate($$brick-01-default)
}

line = step {
    middle_block = connect(
        first_connection_parts.first_connector@top,
        line_parts.middle_block@left,
        discrete_rotation(4),
    ).moving
    second_connector = connect(
        middle_block@right,
        line_parts.second_connector@bottom,
    ).moving
    right_block = connect(
        second_connector@top,
        line_parts.right_block@left,
        discrete_rotation(4),
    ).moving
}

top_connector_parts = step {
    top_connector = allocate($$brick-02-default)
}

top_connector_attachment = step {
    top_connector = connect(
        line.middle_block@top,
        top_connector_parts.top_connector@bottom,
    ).moving
}

top_block_parts = step {
    top_block = allocate($$brick-03-two-color)
}

top_attachment = step {
    enactment = enact(
        top_connector_attachment.top_connector@top,
        top_block_parts.top_block@bottom,
        discrete_rotation(1),
    )
}

top_attachment_finished = step {
    continue_enactment(top_attachment.enactment)
    assert_exhausted()
}
```

## Current Limitations

- BAMS has built-in functions only; user-defined functions are not implemented
  yet.
- BAMS has no syntax for per-step render settings yet.
- `next(...)` only accepts an iterator variable.

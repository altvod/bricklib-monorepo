# Assembly semantics

Match a provided primitive to an accepted primitive by ID. Use the local frame
of each placement, including the port offset on the geometry. Align origins,
opposing connection directions and the reference direction for clocking. Apply
the selected rotation and configured offsets. A continuous symmetry accepts an
angle. A discrete symmetry of order N accepts indices 0 through N−1. When
inferring a discrete choice, normalize the angle modulo 360° and require a match
within 0.000001°. Zero is the default orientation.

A completed connection occupies the named endpoints. A connected subassembly
moves rigidly. Additional pairs must agree with the same final transformation.
Invalid or occupied pairs fail. Enactment exposes intermediate motion and a
continuation before the final placement. See the [walkthrough](../../docs/public/concepts/connections.md),
[angle cases](cases.json) and [placement tests](../../tests/test_assembly_geometry_processor.py).

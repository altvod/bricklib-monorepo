# Source map

[Python](python/README.md) contains the engine and command, HTTP and worker
applications. [TypeScript](typescript/README.md) contains Studio. Each language
owns its build and lockfile. New languages can add an equivalent apps and libs
layout when there is executable code.

Applications can consume libraries. Only contracts and runtime messages cross
application boundaries. Libraries may depend on lower layers through declared
dependencies. Run `just architecture` after reorganizing imports.

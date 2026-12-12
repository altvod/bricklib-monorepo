# Bricklib contracts

These are the current agreements between authors, Studio, the server and workers.
Change them together with their consumers. Each specification links to the executable
schema or grammar that handles the detailed syntax. Keep one copy of each grammar.

| Agreement | What to check |
| --- | --- |
| [Project](project/README.md) | Source ownership, paths, references and configuration |
| [Asset library](asset-library/README.md) | Reusable definitions and serialized IDs |
| [Formula](formula/README.md) | Dimensional expressions and evaluation |
| [BAMS](bams/README.md) | Script identity, scope and execution |
| [Assembly](assembly/README.md) | Geometry, symmetry, occupancy and motion |
| [HTTP](api/README.md) | Studio requests, updates and operations |
| [Tasks](tasks/README.md) | Worker leases, progress, failure and deferred work |
| [Artifacts](artifacts/README.md) | Compiled bundles, exports and downloads |

Run `just test-contracts`. JSON cases are language independent. New implementations
should read the same files and use the bundled [example](../examples/basic) for
integration tests. Binary 3MF models in private projects stay outside this corpus.

# Development

For Studio changes consult the [UI architecture and design guide](architecture/studio/index.md). Update the affected pattern, editor catalogue and public reference when behaviour changes. Exercise manual and automatic refresh where relevant.

Start at the [root guide](../../README.md), then read [service boundaries](services.md)
and the owning module's README. Use the root justfile for cross-language work.
Local environment notes may live in ignored AGENTS.local.md.

| Change | Read and verify |
| --- | --- |
| Python domain or schema | [Conventions](conventions.md), [engine architecture](architecture/index.md), owning package and relevant tests |
| Formula, BAMS, placement | [Contracts](../../contracts/README.md), conformance cases, example execution and public reference |
| Asset editing | [Source editing](architecture/ui-source-editing.md), HTTP payload, visual draft, serialization and save/reload |
| Rendering or scheduling | [Service design](services.md), `just test-render` and `just test-integration` |
| Studio | [Studio](../../src/typescript/apps/studio/README.md), `just test-studio` and the affected browser workflow |

Keep source identity independent of storage. Add the user-visible example and
matching regression test with a behavior change. Keep API, consumers and fixtures
in sync. Run `just verify` before a broad change is considered complete.
See [build tooling](build-tooling.md) for checks with extra runtime requirements.

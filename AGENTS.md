# Working on Bricklib

Start with [README](README.md), [development](docs/internal/development.md),
[service boundaries](docs/internal/services.md) and the affected package README.
Follow the [domain conventions](docs/internal/conventions.md) and relevant
[contracts](contracts/README.md). Read AGENTS.local.md when present. Keep it private.
Before proposing or implementing an extension, check analogous features and
reuse established terminology and design patterns. Flag inconsistent suggested
names and recommend the existing vocabulary. Respect deliberate changes and
explain the reason for departures.
Treat every user-defined ID as opaque. Never hardcode an existing identity,
derive a reference from a naming convention or give an ID special behaviour.
Require explicit references for semantic roles. Follow the
[identifier rules](docs/internal/conventions.md#opaque-identifiers) in every
language, editor, worker and tool. Run `just architecture` and test renaming.
Treat external projects as separate repositories. Never commit their ignored models.
Run the relevant checks from the repository root and report omitted coverage.

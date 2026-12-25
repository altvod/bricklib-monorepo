# Brick Assembly Manual Script

A manual declares its identity in source with `id = $$three-block-line`.
Global brick IDs use `$$`. Set-scoped references use the selected set's aliases.
A named step exposes its assigned results to subsequent steps. A port reference
selects a named connection on an instance. Resolve references before applying
placement and buffer rules. Parsing alone cannot detect an unavailable brick or
an occupied connection. BAMS has no editable tags.

`continue_all_enactments()` continues each active enactment by one stage in one
action. The active set must be nonempty and share one subassembly. Full validation
and compilation require all enactments to finish. Preview prefixes may end earlier.

The [grammar](../../src/python/libs/manuals/src/bricklib_manuals/dsl/parser/lark/grammar.lark)
works with the parser's statement-separator normalization. Use the
[language reference](../../docs/public/reference/bams.md) for scopes and execution.
[Syntax cases](cases.json) test parsing. Execute the [complete manual](../../examples/basic/project/manuals/three-block-line.bams)
to test resolution and assembly.

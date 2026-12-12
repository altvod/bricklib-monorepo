# Formula

The [grammar](../../src/python/libs/expressions/src/bricklib_expressions/evaluation/parser/lark/grammar.lark)
accepts numbers, optional units, bracketed variable names, calls and grouped arithmetic.
Unary negation binds more tightly than multiplication and division, then addition
and subtraction. Binary operators at each level associate left to right.
A hash starts a line comment. Parsing precedes evaluation and resolution to a
target dimension. Accepting a name syntactically does not establish that it exists.

See [operators, functions and units](../../docs/public/reference/formula.md).
[Cases](cases.json) use decimal strings. The unit field identifies the evaluator
result before conversion to a target type.

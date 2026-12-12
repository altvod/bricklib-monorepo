# bricklib-expressions

Parse formulas with Lark, evaluate arithmetic and resolve units. Pass variables through the evaluator context.

[Implementation](src/bricklib_expressions) · [Manifest](pyproject.toml) · [Focused tests](../../../../tests/test_expression_evaluator.py)

## Direct workspace dependencies

[core](../../libs/core/README.md)

## Check from the root

Run `just architecture` and `just test-python`. For a focused run after building Studio, use

```sh
src/python/.venv/bin/python -m unittest discover -s tests -p test_expression_evaluator.py
```

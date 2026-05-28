# Formula

Variable definitions, transformations and other geometric entities
support expressions in the form of formulas.

See also:

- [Project configuration](project-configuration.md)
- [Rendering concepts](rendering.md)
- [BAMS manual scripts](bams.md)
- [Command-line interface](cli.md)

## Syntax

### Numbers and Units

The simplest form of an expression is a number.

Numbers come in two main varieties - unitless and with units.

Supported units:
- `12` - unitless
- `30 mm`, `45 m` - length
- `2 rad`, `90 deg` - angle

### Operators

Binary operators:
- `+` - addition: `[x] + [y]`
- `-` - subtraction: `[x] - [y]`
- `*` - multiplication: `[x] * [y]`
- `/` - division: `[x] / [y]`

Unary operators:
- `-` - negation: `-[x]`

`[x]` and `[y]` here denote variables, but can also represent arbitrary expressions in this case.

### Parentheses

Parentheses (`()`) may be used for grouping and controlling operation order: `[x] - ([y] + [z])`

### Variables

Variable references are enclosed in brackets (`[]`): `[variable_name] + 8`

BAMS quoted formula literals use this same syntax:

```bams
move = translate(dx="0 mm", dy="0 mm", dz="[block_size]")
```

### Functions:

The generic syntax of functions is: `<func_name>(<arg1>, <arg2>, ...)`.

Examples:
- `abs([x] + 5)`
- `log([x], [y])`

See the list of [supported functions](#supported-functions) below.

### Units of Arguments

Usage of units in a single expression depends on the specific operator or function.

### Supported Functions

Function-call syntax supports the following functions:

- `abs(x)` - absolute value of `x`.
- `sqrt(x)` - square root of a unitless value.
- `exp(x)` - exponential function, `e` raised to the power `x`.
- `log(x, base)` - logarithm of `x` in the given unitless `base`.
- `ln(x)` - natural logarithm of unitless `x`.
- `log10(x)` - base-10 logarithm of unitless `x`.
- `sin(x)` - sine of angle `x`; `x` is interpreted in radians.
- `cos(x)` - cosine of angle `x`; `x` is interpreted in radians.
- `tan(x)` - tangent of angle `x`; `x` is interpreted in radians.
- `cot(x)` - cotangent of angle `x`; `x` is interpreted in radians.

Arithmetic operations are supported through the operators listed above:
`+`, `-`, `*`, `/`, and unary `-`.

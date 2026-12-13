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

Variable references are enclosed in brackets (`[]`) and use variable IDs:
`[variable_id] + 8`

We recommend defining distances in library variables and deriving offsets from
those variables. For example, define `block_size` as `20 mm` once and use
`[block_size] / 2` for the center of a face. Use unitless `0` for a zero offset.
Simple angles can be written directly, including `90 deg`, `22.5 deg` and
`10 deg / 3`. In a fraction, put the unit on the numerator. The expression
`10 / 3 deg` divides by an angle.

Projects can [require distance variables](project-configuration.md#distance-literals).
BAMS quoted formulas use the same syntax.

```bams
move = translate(dx="0", dy="0", dz="[block_size]")
```

### Functions:

The generic syntax of functions is: `<func_name>(<arg1>, <arg2>, ...)`.

Examples:
- `abs([x] + 5)`
- `log([x], [y])`
- `pi()`

See the list of [supported functions](#supported-functions) below.

### Units of Arguments

Usage of units in a single expression depends on the specific operator or function.

### Supported Functions

Function-call syntax supports the following functions:

- `pi()` - the mathematical constant pi.
- `e()` - the mathematical constant e.
- `abs(x)` - absolute value of `x`.
- `sqrt(x)` - square root of a unitless value.
- `exp(x)` - exponential function, `e` raised to the power `x`.
- `log(x, base)` - logarithm of `x` in the given unitless `base`.
- `ln(x)` - natural logarithm of unitless `x`.
- `log10(x)` - base-10 logarithm of unitless `x`.
- `sin(x)` - sine of angle `x`; `x` may be in radians or degrees.
- `cos(x)` - cosine of angle `x`; `x` may be in radians or degrees.
- `tan(x)` - tangent of angle `x`; `x` may be in radians or degrees.
- `cot(x)` - cotangent of angle `x`; `x` may be in radians or degrees.
- `asin(x)` - arcsine of unitless `x`, returned in radians.
- `acos(x)` - arccosine of unitless `x`, returned in radians.
- `atan(x)` - arctangent of unitless `x`, returned in radians.
- `acot(x)` - arccotangent of unitless `x`, returned in radians.
- `asin_deg(x)` - arcsine of unitless `x`, returned in degrees.
- `acos_deg(x)` - arccosine of unitless `x`, returned in degrees.
- `atan_deg(x)` - arctangent of unitless `x`, returned in degrees.
- `acot_deg(x)` - arccotangent of unitless `x`, returned in degrees.

Arithmetic operations are supported through the operators listed above:
`+`, `-`, `*`, `/`, and unary `-`.

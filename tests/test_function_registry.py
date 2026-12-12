import decimal
import unittest

from bricklib_core.exc import EvaluationError, UnitResolutionError
from bricklib_expressions.evaluation.functions.function import Function
from bricklib_expressions.evaluation.functions.registry import FUNCTION_REGISTRY
from bricklib_expressions.evaluation.functions.strategy import (
    FixedUnitStrategy,
    IndexedArgumentUnitStrategy,
    ProductUnitStrategy,
    QuotientUnitStrategy,
    SameUnitArgumentStrategy,
)
from bricklib_expressions.evaluation.quantity import Unit


class FunctionRegistryTest(unittest.TestCase):
    def test_registry_contains_every_function(self) -> None:
        self.assertEqual(set(FUNCTION_REGISTRY.functions), set(Function))

    def test_registry_entries_use_function_values_as_names(self) -> None:
        for function, definition in FUNCTION_REGISTRY.functions.items():
            self.assertEqual(definition.name, function.value)

    def test_unknown_function_raises_evaluation_error(self) -> None:
        with self.assertRaises(EvaluationError):
            FUNCTION_REGISTRY.get_function("unknown")  # type: ignore[arg-type]

    def test_registered_implementations(self) -> None:
        two = decimal.Decimal("2")
        eight = decimal.Decimal("8")

        self.assertEqual(
            FUNCTION_REGISTRY.get_function(Function.PLUS)
            .variants[0]
            .implementation(two, eight),
            decimal.Decimal("10"),
        )
        self.assertAlmostEqual(
            FUNCTION_REGISTRY.get_function(Function.LOG)
            .variants[0]
            .implementation(eight, two),
            decimal.Decimal("3"),
            places=25,
        )
        self.assertEqual(
            FUNCTION_REGISTRY.get_function(Function.COS)
            .variants[0]
            .implementation(decimal.Decimal("0")),
            decimal.Decimal("1.0"),
        )

    def test_trigonometric_functions_have_radian_and_degree_variants(self) -> None:
        for function in (Function.SIN, Function.COS, Function.TAN, Function.COT):
            with self.subTest(function=function):
                definition = FUNCTION_REGISTRY.get_function(function)

                self.assertEqual(len(definition.variants), 2)
                self.assertEqual(
                    definition.variants[0].strategy.evaluate_units([Unit.RADIANS]),
                    Unit.NONE,
                )
                self.assertEqual(
                    definition.variants[1].strategy.evaluate_units([Unit.DEGREES]),
                    Unit.NONE,
                )


class UnitEvaluationStrategyTest(unittest.TestCase):
    def test_same_unit_strategy(self) -> None:
        strategy = SameUnitArgumentStrategy()

        self.assertEqual(
            strategy.evaluate_units([Unit.MILLIMETERS, Unit.MILLIMETERS]),
            Unit.MILLIMETERS,
        )
        with self.assertRaises(UnitResolutionError):
            strategy.evaluate_units([Unit.MILLIMETERS, Unit.METERS])

    def test_fixed_unit_strategy(self) -> None:
        strategy = FixedUnitStrategy(Unit.NONE, Unit.NONE)

        self.assertEqual(strategy.evaluate_units([Unit.NONE]), Unit.NONE)
        with self.assertRaises(UnitResolutionError):
            strategy.evaluate_units([Unit.RADIANS])

    def test_indexed_argument_unit_strategy(self) -> None:
        strategy = IndexedArgumentUnitStrategy(0)

        self.assertEqual(
            strategy.evaluate_units([Unit.METERS, Unit.NONE]),
            Unit.METERS,
        )
        with self.assertRaises(UnitResolutionError):
            strategy.evaluate_units([Unit.METERS, Unit.MILLIMETERS])

    def test_product_unit_strategy(self) -> None:
        strategy = ProductUnitStrategy()

        self.assertEqual(
            strategy.evaluate_units([Unit.NONE, Unit.MILLIMETERS]),
            Unit.MILLIMETERS,
        )
        with self.assertRaises(UnitResolutionError):
            strategy.evaluate_units([Unit.METERS, Unit.MILLIMETERS])

    def test_quotient_unit_strategy(self) -> None:
        strategy = QuotientUnitStrategy()

        self.assertEqual(
            strategy.evaluate_units([Unit.MILLIMETERS, Unit.NONE]),
            Unit.MILLIMETERS,
        )
        self.assertEqual(
            strategy.evaluate_units([Unit.MILLIMETERS, Unit.MILLIMETERS]),
            Unit.NONE,
        )
        with self.assertRaises(UnitResolutionError):
            strategy.evaluate_units([Unit.NONE, Unit.MILLIMETERS])

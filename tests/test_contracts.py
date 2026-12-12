"""Language-neutral syntax and geometry fixtures."""

import json
import unittest
from decimal import Decimal
from pathlib import Path

from bricklib_assembly.connection import DiscreteAssemblyRotationSymmetry
from bricklib_assembly.geometry_processor import _connection_rotation_from_angle_degrees
from bricklib_core.exc import EvaluationError
from bricklib_core.formula.formula import Formula
from bricklib_expressions.evaluation.formula_evaluator import FormulaEvaluator
from bricklib_manuals.dsl.errors import ManualDslParseError
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser


def cases(name):
    return json.loads((Path("contracts") / name / "cases.json").read_text())


class ConformanceTests(unittest.TestCase):
    def test_formula(self):
        evaluator = FormulaEvaluator()
        for case in cases("formula"):
            with self.subTest(case=case):
                formula = Formula(case["source"])
                if case.get("error") == "parse":
                    with self.assertRaises(EvaluationError):
                        evaluator.evaluate(formula)
                else:
                    value = evaluator.evaluate(formula)
                    self.assertEqual(value.value, Decimal(case["value"]))
                    self.assertEqual(value.unit.name, case["unit"])

    def test_bams(self):
        parser = LarkManualDslParser()
        for case in cases("bams"):
            with self.subTest(case=case):
                if case["valid"]:
                    parser.parse(case["source"])
                else:
                    with self.assertRaises(ManualDslParseError):
                        parser.parse(case["source"])

    def test_indexed_rotation(self):
        for case in cases("assembly"):
            with self.subTest(case=case):
                valid, rotation = _connection_rotation_from_angle_degrees(
                    case["degrees"], DiscreteAssemblyRotationSymmetry(case["count"])
                )
                self.assertEqual(valid, case["index"] is not None)
                if valid:
                    self.assertEqual(rotation.index if rotation else 0, case["index"])

from __future__ import annotations

import dataclasses

from bricklib.manual.dsl.ast import ManualDslDocument
from bricklib.manual.dsl.parser.base import ManualDslParser
from bricklib.manual.dsl.parser.lark.parser import LarkManualDslParser
from bricklib.manual.interpreter.interpreter import ManualDslInterpreter
from bricklib.manual.plan.model import ManualPlan
from bricklib.manual.plan.results import ManualPlanResult
from bricklib.manual.plan.runner import ManualPlanRunner


@dataclasses.dataclass(frozen=True)
class ManualDslCompilation:
    """
    Result of compiling manual DSL source into a processor-facing plan.
    """

    document: ManualDslDocument
    plan: ManualPlan


@dataclasses.dataclass(frozen=True)
class ManualDslRunResult:
    """
    Result of compiling, executing, and rendering manual DSL source.
    """

    document: ManualDslDocument
    plan: ManualPlan
    result: ManualPlanResult


@dataclasses.dataclass(frozen=True)
class ManualDslRunner:
    """
    Compiles manual DSL source and runs the resulting manual plan.
    """

    plan_runner: ManualPlanRunner
    parser: ManualDslParser = dataclasses.field(default_factory=LarkManualDslParser)
    interpreter: ManualDslInterpreter = dataclasses.field(
        default_factory=ManualDslInterpreter
    )

    def compile_source(self, source: str) -> ManualDslCompilation:
        """
        Compile manual DSL source into a manual plan.
        """
        return self.compile_document(self.parser.parse(source))

    def compile_document(self, document: ManualDslDocument) -> ManualDslCompilation:
        """
        Compile a parsed manual DSL document into a manual plan.
        """
        return ManualDslCompilation(
            document=document,
            plan=self.interpreter.interpret(document),
        )

    def run_source(self, source: str) -> ManualDslRunResult:
        """
        Compile, execute, and render manual DSL source.
        """
        return self.run_document(self.parser.parse(source))

    def run_document(self, document: ManualDslDocument) -> ManualDslRunResult:
        """
        Compile, execute, and render a parsed manual DSL document.
        """
        compilation = self.compile_document(document)
        return ManualDslRunResult(
            document=compilation.document,
            plan=compilation.plan,
            result=self.plan_runner.run(compilation.plan),
        )

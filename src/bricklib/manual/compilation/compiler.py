from __future__ import annotations

import dataclasses

from bricklib.manual.compilation.model import (
    CompiledManualBuildInfo,
    CompiledManualManifest,
    StepOutputKind,
)
from bricklib.manual.compilation.store import (
    BeginCompiledManualWriteRequest,
    CompiledManualStore,
    WriteCompiledManualStepRequest,
)
from bricklib.manual.dsl.ast import ManualDslDocument
from bricklib.manual.dsl.parser.base import ManualDslParser
from bricklib.manual.dsl.parser.lark.parser import LarkManualDslParser
from bricklib.manual.interpreter.interpreter import ManualDslInterpreter
from bricklib.manual.output import (
    BufferStepOutput,
    ComplexStepOutput,
    NoStepOutput,
    StepOutput,
    SubassemblyRepetitionStepOutput,
    SubassemblyStepOutput,
)
from bricklib.manual.plan.model import ManualPlan
from bricklib.manual.plan.runner import ManualPlanRunner


@dataclasses.dataclass(frozen=True)
class ManualCompilationRequest:
    """
    Request to compile manual DSL source into a reusable compiled manual bundle.
    """

    source: str
    build_info: CompiledManualBuildInfo = dataclasses.field(
        default_factory=CompiledManualBuildInfo
    )

    def __post_init__(self) -> None:
        if not self.source:
            raise ValueError("Manual compilation source cannot be empty")


@dataclasses.dataclass(frozen=True)
class ManualDocumentCompilationRequest:
    """
    Request to compile an already parsed manual DSL document.
    """

    document: ManualDslDocument
    build_info: CompiledManualBuildInfo = dataclasses.field(
        default_factory=CompiledManualBuildInfo
    )
    plan: ManualPlan | None = None


@dataclasses.dataclass(frozen=True)
class ManualCompilationResult:
    """
    Result of compiling DSL source into a persisted compiled manual bundle.
    """

    document: ManualDslDocument
    plan: ManualPlan
    manifest: CompiledManualManifest


@dataclasses.dataclass(frozen=True)
class ManualCompiler:
    """
    Compiles manual DSL into a persisted reusable compiled manual bundle.
    """

    plan_runner: ManualPlanRunner
    store: CompiledManualStore
    parser: ManualDslParser = dataclasses.field(default_factory=LarkManualDslParser)
    interpreter: ManualDslInterpreter = dataclasses.field(
        default_factory=ManualDslInterpreter
    )

    def compile_source(
        self,
        request: ManualCompilationRequest,
    ) -> ManualCompilationResult:
        """
        Parse, interpret, execute, render, and persist manual DSL source.
        """
        document = self.parser.parse(request.source)
        return self.compile_document(
            ManualDocumentCompilationRequest(
                document=document,
                build_info=request.build_info,
            )
        )

    def compile_document(
        self,
        request: ManualDocumentCompilationRequest,
    ) -> ManualCompilationResult:
        """
        Interpret, execute, render, and persist an already parsed manual DSL document.
        """
        plan = request.plan or self.interpreter.interpret(request.document)
        session = self.store.begin_write(
            BeginCompiledManualWriteRequest(build_info=request.build_info)
        )
        try:
            for index, step_result in enumerate(
                self.plan_runner.iter_steps(plan),
                start=1,
            ):
                output_kind = step_output_kind(step_result.processor_result.output)
                session.write_step(
                    WriteCompiledManualStepRequest(
                        index=index,
                        step_name=step_result.step_name,
                        output_kind=output_kind,
                        visible=output_kind != StepOutputKind.NO_OUTPUT,
                        image=None
                        if output_kind == StepOutputKind.NO_OUTPUT
                        else step_result.image,
                        tags=step_result.tags,
                    )
                )
            manifest = session.finish()
        except Exception:
            session.abort()
            raise

        return ManualCompilationResult(
            document=request.document,
            plan=plan,
            manifest=manifest,
        )


def step_output_kind(output: StepOutput) -> StepOutputKind:
    """
    Return the compiled-manifest output kind for a manual step output.
    """
    if isinstance(output, NoStepOutput):
        return StepOutputKind.NO_OUTPUT
    if isinstance(output, SubassemblyStepOutput):
        return StepOutputKind.SUBASSEMBLY
    if isinstance(output, SubassemblyRepetitionStepOutput):
        return StepOutputKind.SUBASSEMBLY_REPETITION
    if isinstance(output, BufferStepOutput):
        return StepOutputKind.BUFFER
    if isinstance(output, ComplexStepOutput):
        return StepOutputKind.COMPLEX

    raise TypeError(f"Unsupported step output {type(output).__name__}")

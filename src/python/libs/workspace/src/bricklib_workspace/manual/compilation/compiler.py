from __future__ import annotations

import dataclasses

from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_manuals.compilation.model import (
    CompiledManualBuildInfo,
    CompiledManualManifest,
    StepOutputKind,
)
from bricklib_manuals.compilation.store import (
    BeginCompiledManualWriteRequest,
    CompiledManualStore,
    WriteCompiledManualStepRequest,
)
from bricklib_manuals.dsl.ast import ManualDslDocument
from bricklib_manuals.dsl.parser.base import ManualDslParser
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser
from bricklib_manuals.output import (
    BufferStepOutput,
    ComplexStepOutput,
    NoStepOutput,
    StepOutput,
    SubassemblyRepetitionStepOutput,
    SubassemblyStepOutput,
)
from bricklib_manuals.progress import (
    ManualProgress,
    ManualProgressReporter,
    NullManualProgressReporter,
)
from bricklib_workspace.manual.interpreter.interpreter import ManualDslInterpreter
from bricklib_workspace.manual.plan.model import ManualPlan
from bricklib_workspace.manual.plan.runner import ManualPlanRunner


@dataclasses.dataclass(frozen=True)
class ManualCompilationRequest:
    """
    Request to compile manual DSL source into a reusable compiled manual bundle.
    """

    source: str
    build_info: CompiledManualBuildInfo = dataclasses.field(
        default_factory=CompiledManualBuildInfo
    )
    progress_reporter: ManualProgressReporter = dataclasses.field(
        default_factory=NullManualProgressReporter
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
    progress_reporter: ManualProgressReporter = dataclasses.field(
        default_factory=NullManualProgressReporter
    )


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
        request.progress_reporter.update(
            ManualProgress(stage_id="parse_manual", stage_label="Parsing manual")
        )
        document = self.parser.parse(request.source)
        return self.compile_document(
            ManualDocumentCompilationRequest(
                document=document,
                build_info=request.build_info,
                progress_reporter=request.progress_reporter,
            )
        )

    def compile_document(
        self,
        request: ManualDocumentCompilationRequest,
    ) -> ManualCompilationResult:
        """
        Interpret, execute, render, and persist an already parsed manual DSL document.
        """
        request.progress_reporter.update(
            ManualProgress(stage_id="plan_manual", stage_label="Planning manual")
        )
        plan = request.plan or self.interpreter.interpret(request.document)
        step_total = len(plan.steps)
        request.progress_reporter.update(
            ManualProgress(
                stage_id="compile_manual_steps",
                stage_label="Compiling manual steps",
                stage_completed=0,
                stage_total=step_total if step_total else None,
            )
        )
        session = self.store.begin_write(
            BeginCompiledManualWriteRequest(build_info=request.build_info)
        )
        try:
            for index, step_result in enumerate(
                self.plan_runner.iter_steps(plan),
                start=1,
            ):
                raise_if_cancelled()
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
                request.progress_reporter.update(
                    ManualProgress(
                        stage_id="compile_manual_steps",
                        stage_label="Compiling manual steps",
                        stage_completed=index,
                        stage_total=step_total,
                        message=f"Compiled manual step {index} of {step_total}",
                    )
                )
                raise_if_cancelled()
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

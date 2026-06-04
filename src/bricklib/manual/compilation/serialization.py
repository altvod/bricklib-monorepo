from __future__ import annotations

import decimal
from typing import Any

import yaml

from bricklib.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib.manual.compilation.model import (
    COMPILED_MANUAL_SCHEMA_VERSION,
    CompiledManualBuildInfo,
    CompiledManualCompilerInfo,
    CompiledManualDependencyInfo,
    CompiledManualManifest,
    CompiledManualSourceInfo,
    CompiledManualStep,
    CompiledStepImageMetadata,
    CompiledStepImageRef,
    StepOutputKind,
)
from bricklib.rendering.output import ImageSize, OutputResolution, PhysicalSize


def dump_manifest_yaml(manifest: CompiledManualManifest) -> str:
    """
    Serialize a compiled manual manifest to YAML.
    """
    return yaml.safe_dump(
        manifest_to_data(manifest),
        sort_keys=False,
        allow_unicode=False,
    )


def load_manifest_yaml(source: str) -> CompiledManualManifest:
    """
    Deserialize a compiled manual manifest from YAML.
    """
    data = yaml.safe_load(source)
    if not isinstance(data, dict):
        raise ValueError("Compiled manual manifest YAML must contain a mapping")

    return manifest_from_data(data)


def manifest_to_data(manifest: CompiledManualManifest) -> dict[str, Any]:
    """
    Convert a compiled manual manifest to plain YAML-compatible data.
    """
    return {
        "schema_version": manifest.schema_version,
        "build_info": build_info_to_data(manifest.build_info),
        "steps": [step_to_data(step) for step in manifest.steps],
    }


def manifest_from_data(data: dict[str, Any]) -> CompiledManualManifest:
    """
    Convert plain manifest data into compiled manual manifest DTOs.
    """
    source_schema_version = int(data["schema_version"])
    schema_version = (
        COMPILED_MANUAL_SCHEMA_VERSION
        if source_schema_version == 1
        else source_schema_version
    )
    return CompiledManualManifest(
        schema_version=schema_version,
        build_info=build_info_from_data(data.get("build_info") or {}),
        steps=tuple(
            step_from_data(step, source_schema_version) for step in data["steps"]
        ),
    )


def build_info_to_data(build_info: CompiledManualBuildInfo) -> dict[str, Any]:
    """
    Convert compiled manual build metadata to plain data.
    """
    return {
        "source_name": build_info.source_name,
        "source": source_info_to_data(build_info.source)
        if build_info.source is not None
        else None,
        "dependencies": [
            dependency_info_to_data(dependency)
            for dependency in build_info.dependencies
        ],
        "compiler": compiler_info_to_data(build_info.compiler)
        if build_info.compiler is not None
        else None,
    }


def build_info_from_data(data: dict[str, Any]) -> CompiledManualBuildInfo:
    """
    Convert plain build metadata data into a DTO.
    """
    source_data = data.get("source")
    compiler_data = data.get("compiler")
    return CompiledManualBuildInfo(
        source_name=data.get("source_name"),
        source=source_info_from_data(source_data) if source_data is not None else None,
        dependencies=tuple(
            dependency_info_from_data(dependency)
            for dependency in data.get("dependencies", ())
        ),
        compiler=compiler_info_from_data(compiler_data)
        if compiler_data is not None
        else None,
    )


def source_info_to_data(source: CompiledManualSourceInfo) -> dict[str, Any]:
    """
    Convert compiled manual source metadata to plain data.
    """
    return {"path": source.path, "hash": source.hash}


def source_info_from_data(data: dict[str, Any]) -> CompiledManualSourceInfo:
    """
    Convert plain source metadata into a DTO.
    """
    return CompiledManualSourceInfo(path=str(data["path"]), hash=str(data["hash"]))


def dependency_info_to_data(
    dependency: CompiledManualDependencyInfo,
) -> dict[str, Any]:
    """
    Convert compiled manual dependency metadata to plain data.
    """
    return {
        "type": dependency.type,
        "id": dependency.id,
        "hash": dependency.hash,
    }


def dependency_info_from_data(
    data: dict[str, Any],
) -> CompiledManualDependencyInfo:
    """
    Convert plain dependency metadata into a DTO.
    """
    return CompiledManualDependencyInfo(
        type=str(data["type"]),
        id=str(data["id"]),
        hash=str(data["hash"]),
    )


def compiler_info_to_data(
    compiler: CompiledManualCompilerInfo,
) -> dict[str, Any]:
    """
    Convert compiled manual compiler metadata to plain data.
    """
    return {
        "version": compiler.version,
        "config_hash": compiler.config_hash,
    }


def compiler_info_from_data(data: dict[str, Any]) -> CompiledManualCompilerInfo:
    """
    Convert plain compiler metadata into a DTO.
    """
    return CompiledManualCompilerInfo(
        version=data.get("version"),
        config_hash=data.get("config_hash"),
    )


def step_to_data(step: CompiledManualStep) -> dict[str, Any]:
    """
    Convert one compiled manual step to plain data.
    """
    return {
        "index": step.index,
        "name": step.name,
        "output_kind": step.output_kind.value,
        "visible": step.visible,
        "image": image_ref_to_data(step.image) if step.image is not None else None,
    }


def step_from_data(data: dict[str, Any], schema_version: int) -> CompiledManualStep:
    """
    Convert plain step data into a compiled manual step DTO.
    """
    image_data = data.get("image")
    return CompiledManualStep(
        index=int(data["index"]),
        name=str(data["name"]),
        output_kind=_step_output_kind_from_data(
            str(data["output_kind"]),
            schema_version,
        ),
        visible=bool(data["visible"]),
        image=image_ref_from_data(image_data) if image_data is not None else None,
    )


def _step_output_kind_from_data(value: str, schema_version: int) -> StepOutputKind:
    if schema_version == 1:
        value = {
            "assembly-part": StepOutputKind.SUBASSEMBLY.value,
            "assembly-part-multiplication": (
                StepOutputKind.SUBASSEMBLY_MULTIPLICATION.value
            ),
        }.get(value, value)
    return StepOutputKind(value)


def image_ref_to_data(image_ref: CompiledStepImageRef) -> dict[str, Any]:
    """
    Convert one compiled step image reference to plain data.
    """
    return {
        "path": image_ref.path,
        "metadata": image_metadata_to_data(image_ref.metadata),
    }


def image_ref_from_data(data: dict[str, Any]) -> CompiledStepImageRef:
    """
    Convert plain image reference data into a DTO.
    """
    return CompiledStepImageRef(
        path=str(data["path"]),
        metadata=image_metadata_from_data(data["metadata"]),
    )


def image_metadata_to_data(metadata: CompiledStepImageMetadata) -> dict[str, Any]:
    """
    Convert compiled step image metadata to plain data.
    """
    return {
        "mime_type": metadata.mime_type,
        "pixel_size": image_size_to_data(metadata.pixel_size),
        "physical_size": physical_size_to_data(metadata.physical_size)
        if metadata.physical_size is not None
        else None,
        "resolution": resolution_to_data(metadata.resolution)
        if metadata.resolution is not None
        else None,
    }


def image_metadata_from_data(data: dict[str, Any]) -> CompiledStepImageMetadata:
    """
    Convert plain image metadata into a DTO.
    """
    physical_size_data = data.get("physical_size")
    resolution_data = data.get("resolution")
    return CompiledStepImageMetadata(
        mime_type=str(data["mime_type"]),
        pixel_size=image_size_from_data(data["pixel_size"]),
        physical_size=physical_size_from_data(physical_size_data)
        if physical_size_data is not None
        else None,
        resolution=resolution_from_data(resolution_data)
        if resolution_data is not None
        else None,
    )


def image_size_to_data(size: ImageSize) -> dict[str, Any]:
    """
    Convert image pixel dimensions to plain data.
    """
    return {"width_px": size.width_px, "height_px": size.height_px}


def image_size_from_data(data: dict[str, Any]) -> ImageSize:
    """
    Convert plain image pixel dimensions into a DTO.
    """
    return ImageSize(width_px=int(data["width_px"]), height_px=int(data["height_px"]))


def physical_size_to_data(size: PhysicalSize) -> dict[str, Any]:
    """
    Convert physical image dimensions to plain data.
    """
    return {
        "width": distance_to_data(size.width),
        "height": distance_to_data(size.height),
    }


def physical_size_from_data(data: dict[str, Any]) -> PhysicalSize:
    """
    Convert plain physical image dimensions into a DTO.
    """
    return PhysicalSize(
        width=distance_from_data(data["width"]),
        height=distance_from_data(data["height"]),
    )


def distance_to_data(distance: Distance) -> dict[str, Any]:
    """
    Convert a distance quantity to plain data.
    """
    return {
        "value": str(distance.value),
        "unit": distance.unit.name.lower(),
    }


def distance_from_data(data: dict[str, Any]) -> Distance:
    """
    Convert plain distance data into a distance quantity.
    """
    return Distance(
        value=decimal.Decimal(str(data["value"])),
        unit=DistanceUnit[str(data["unit"]).upper()],
    )


def resolution_to_data(resolution: OutputResolution) -> dict[str, Any]:
    """
    Convert output resolution to plain data.
    """
    return {"dpi": resolution.dpi}


def resolution_from_data(data: dict[str, Any]) -> OutputResolution:
    """
    Convert plain resolution data into an output resolution DTO.
    """
    return OutputResolution(dpi=int(data["dpi"]))

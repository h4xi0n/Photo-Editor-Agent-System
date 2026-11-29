"""PEAS Pydantic v2 data contracts and error taxonomy."""

from peas.models.errors import (
    PeasCorruptInputError,
    PeasError,
    PeasMissingExtraError,
    PeasQCFailedError,
    PeasStateCorruptError,
)
from peas.models.handoff import HandoffBrief
from peas.models.manifest import ExportedArtifact, RenderManifest
from peas.models.mask import MaskDescriptor
from peas.models.probe import ExifMetadata, HistogramSummary, PhotoProbeManifest
from peas.models.qc import QCAuditReport, QCCheckResult
from peas.models.recipe import (
    CropBox,
    EffectsSpec,
    ExportTarget,
    GeometrySpec,
    GlobalGradeSpec,
    LocalMaskLayer,
    PhotoEditRecipe,
    RestorationSpec,
)

__all__ = [
    "CropBox",
    "EffectsSpec",
    "ExifMetadata",
    "ExportTarget",
    "ExportedArtifact",
    "GeometrySpec",
    "GlobalGradeSpec",
    "HandoffBrief",
    "HistogramSummary",
    "LocalMaskLayer",
    "MaskDescriptor",
    "PeasCorruptInputError",
    "PeasError",
    "PeasMissingExtraError",
    "PeasQCFailedError",
    "PeasStateCorruptError",
    "PhotoEditRecipe",
    "PhotoProbeManifest",
    "QCAuditReport",
    "QCCheckResult",
    "RenderManifest",
    "RestorationSpec",
]

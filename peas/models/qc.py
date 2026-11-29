"""QCAuditReport contract emitted by Tier 5 Photo Quality Quartet."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class QCCheckResult(BaseModel):
    """Result of an individual Photo QC Quartet check."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: Literal["clipping", "skin_tone", "sharpness_halo", "metadata_icc"]
    passed: bool
    metric_value: float
    threshold: float
    detail: str = ""


class QCAuditReport(BaseModel):
    """Aggregated Tier 5 Photo QC Quartet report."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Literal["PASS", "FAIL"]
    checks: dict[str, QCCheckResult] = Field(default_factory=dict)
    remediation_target: Literal["peas-colorist", "peas-local-grader"] | None = None
    notes: str = ""

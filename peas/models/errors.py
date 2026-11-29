"""Error taxonomy for PEAS."""

from __future__ import annotations

from pathlib import Path
from typing import Literal


class PeasError(Exception):
    """Base exception for all PEAS errors."""

    def __init__(self, error_code: str, detail: str) -> None:
        self.error_code = error_code
        self.detail = detail
        super().__init__(f"[{error_code}] {detail}")


class PeasMissingExtraError(PeasError):
    """Raised before Tier 3 when a required optional extra is not installed."""

    def __init__(
        self,
        extra: Literal["raw", "color", "ai-mask", "vips"],
        install_hint: str | None = None,
    ) -> None:
        self.extra = extra
        self.install_hint = install_hint or f"pip install 'peas[{extra}]' (or uv sync --extra {extra})"
        super().__init__(
            error_code="PEAS_MISSING_EXTRA",
            detail=f"Optional extra '[{extra}]' is required. Install with: {self.install_hint}",
        )


class PeasCorruptInputError(PeasError):
    """Raised on 0-byte, truncated, or undecodable input photo files."""

    def __init__(self, path: Path | str, reason: str) -> None:
        self.path = Path(path)
        self.reason = reason
        super().__init__(
            error_code="PEAS_CORRUPT_INPUT",
            detail=f"Corrupt or unreadable input '{self.path}': {reason}",
        )


class PeasQCFailedError(PeasError):
    """Raised when Photo QC Quartet fails after exhausting max_qc_retries."""

    def __init__(self, failed_checks: list[str], retry_count: int) -> None:
        self.failed_checks = list(failed_checks)
        self.retry_count = retry_count
        super().__init__(
            error_code="PEAS_QC_FAILED",
            detail=f"Photo QC Quartet failed after {retry_count} retries: {', '.join(self.failed_checks)}",
        )


class PeasStateCorruptError(PeasError):
    """Raised when .peas/handoffs/ JSON fails schema or integrity validation."""

    def __init__(self, handoff_path: Path | str, reason: str) -> None:
        self.handoff_path = Path(handoff_path)
        self.reason = reason
        super().__init__(
            error_code="PEAS_STATE_CORRUPT",
            detail=f"Corrupt handoff state '{self.handoff_path}': {reason}",
        )

"""Test #2: PeasError taxonomy attributes and actionable hints."""

from __future__ import annotations

from pathlib import Path

from peas.models import (
    PeasCorruptInputError,
    PeasError,
    PeasMissingExtraError,
    PeasQCFailedError,
    PeasStateCorruptError,
)


def test_error_taxonomy_attributes() -> None:
    err_extra = PeasMissingExtraError("raw")
    assert isinstance(err_extra, PeasError)
    assert err_extra.error_code == "PEAS_MISSING_EXTRA"
    assert "raw" in err_extra.install_hint

    err_corrupt = PeasCorruptInputError(Path("bad.jpg"), "0 bytes")
    assert isinstance(err_corrupt, PeasError)
    assert err_corrupt.error_code == "PEAS_CORRUPT_INPUT"
    assert "0 bytes" in err_corrupt.detail

    err_qc = PeasQCFailedError(["clipping"], retry_count=2)
    assert isinstance(err_qc, PeasError)
    assert err_qc.error_code == "PEAS_QC_FAILED"
    assert err_qc.retry_count == 2

    err_state = PeasStateCorruptError(Path(".peas/handoffs/x.json"), "bad json")
    assert isinstance(err_state, PeasError)
    assert err_state.error_code == "PEAS_STATE_CORRUPT"

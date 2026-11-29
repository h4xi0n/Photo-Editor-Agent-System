"""Test #16: Tier 6 Documenter & Publisher SHA-256 integrity."""

from __future__ import annotations

import hashlib
from pathlib import Path

from peas.core.publisher import publish_delivery
from peas.utils.paths import PeasPaths


def test_publisher_emits_manifest_with_valid_sha256(tmp_path: Path) -> None:
    paths = PeasPaths(tmp_path)
    paths.ensure_task_dirs("pub1")
    out_file = tmp_path / "render.tiff"
    payload = b"synthetic-16bit-tiff-bytes"
    out_file.write_bytes(payload)

    manifest = publish_delivery(
        task_id="pub1",
        exported_files=[(out_file, "TIFF", 16, "sRGB")],
        paths=paths,
    )
    expected_sha = hashlib.sha256(payload).hexdigest()
    assert manifest.outputs[0].sha256 == expected_sha
    assert paths.render_manifest_file("pub1").exists()

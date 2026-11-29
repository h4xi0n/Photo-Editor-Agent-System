"""Test #18: Plugin manifests, IDE declarations, and 37-skill roster parity."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

ENTRYPOINTS = {"peas", "peas-lite", "photo-editor-agent-system"}


def _parse_frontmatter(skill_md: Path) -> dict[str, object]:
    text = skill_md.read_text(encoding="utf-8")
    assert text.startswith("---\n"), f"{skill_md} missing YAML frontmatter"
    _, fm_block, _ = text.split("---\n", 2)
    parsed = yaml.safe_load(fm_block)
    assert isinstance(parsed, dict), f"{skill_md} frontmatter must be a mapping"
    return parsed


def test_plugin_manifests_valid() -> None:
    root_manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    assert root_manifest["license"] == "MIT"
    assert "author" in root_manifest
    assert len(root_manifest["suggestedPrompts"]) >= 1
    assert (ROOT / root_manifest["rules"]).exists()
    assert len(root_manifest["skills"]) == 37

    for skill_rel in root_manifest["skills"]:
        skill_dir = ROOT / skill_rel
        assert (skill_dir / "SKILL.md").exists(), f"Missing SKILL.md in {skill_dir}"

    claude_manifest_path = ROOT / ".claude-plugin" / "plugin.json"
    claude_manifest = json.loads(claude_manifest_path.read_text(encoding="utf-8"))
    assert claude_manifest["license"] == "MIT"
    assert "author" in claude_manifest
    assert (claude_manifest_path.parent / claude_manifest["rules"]).resolve().exists()
    assert len(claude_manifest["skills"]) == 37

    claude_skill_names = [Path(s).name for s in claude_manifest["skills"]]
    root_skill_names = [Path(s).name for s in root_manifest["skills"]]
    assert claude_skill_names == root_skill_names

    for skill_rel in claude_manifest["skills"]:
        skill_dir = (claude_manifest_path.parent / skill_rel).resolve()
        assert (skill_dir / "SKILL.md").exists(), f"Missing SKILL.md in {skill_dir}"


def test_all_37_skills_frontmatter_and_output_contract() -> None:
    skill_dirs = sorted(p for p in (ROOT / "skills").iterdir() if p.is_dir())
    assert len(skill_dirs) == 37

    for skill_dir in skill_dirs:
        skill_md = skill_dir / "SKILL.md"
        assert skill_md.exists()
        fm = _parse_frontmatter(skill_md)
        assert fm.get("name") == skill_dir.name
        assert isinstance(fm.get("description"), str) and len(str(fm["description"])) > 10

        body = skill_md.read_text(encoding="utf-8")
        if skill_dir.name in ENTRYPOINTS:
            assert "disable-model-invocation" not in fm
        else:
            assert fm.get("disable-model-invocation") is True
            assert "## Output Format" in body
            assert "DONE" in body


def test_ide_declarations_exist() -> None:
    required_files = [
        ROOT / "CLAUDE.md",
        ROOT / "rules" / "AGENTS.md",
        ROOT / ".cursor" / "commands" / "peas.md",
        ROOT / ".cursor" / "commands" / "peas-lite.md",
        ROOT / ".cursor" / "rules" / "peas.mdc",
        ROOT / ".agents" / "skills" / "peas" / "SKILL.md",
        ROOT / ".agents" / "skills" / "peas-lite" / "SKILL.md",
    ]
    for path in required_files:
        assert path.exists(), f"Missing IDE/MAS declaration: {path}"

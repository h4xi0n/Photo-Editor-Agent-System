"""Atomic persistence for `.peas/handoffs/` and context manifests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from peas.models import HandoffBrief, PeasStateCorruptError
from peas.utils.atomic import atomic_write_json
from peas.utils.paths import PeasPaths

ModelT = TypeVar("ModelT", bound=BaseModel)


def save_handoff(brief: HandoffBrief, paths: PeasPaths) -> Path:
    """Persist *brief* atomically to `.peas/handoffs/<task_id>.json`."""
    paths.ensure_task_dirs(brief.task_id)
    target = paths.handoff_file(brief.task_id)
    return atomic_write_json(target, brief.model_dump(mode="json"))


def load_handoff(task_id: str, paths: PeasPaths) -> HandoffBrief:
    """Load and validate `.peas/handoffs/<task_id>.json`, raising PeasStateCorruptError on failure."""
    target = paths.handoff_file(task_id)
    if not target.exists():
        raise PeasStateCorruptError(target, "Handoff file does not exist")
    try:
        raw_text = target.read_text(encoding="utf-8")
        data = json.loads(raw_text)
        return HandoffBrief.model_validate(data)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValidationError) as exc:
        raise PeasStateCorruptError(target, str(exc)) from exc


def save_model(model: BaseModel, target: Path | str) -> Path:
    """Atomically write any Pydantic v2 model to *target*."""
    return atomic_write_json(target, model.model_dump(mode="json"))


def load_model(model_cls: type[ModelT], target: Path | str) -> ModelT:
    """Load and validate a Pydantic v2 model from *target*."""
    path = Path(target)
    if not path.exists():
        raise PeasStateCorruptError(path, "State file does not exist")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return model_cls.model_validate(data)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValidationError) as exc:
        raise PeasStateCorruptError(path, str(exc)) from exc

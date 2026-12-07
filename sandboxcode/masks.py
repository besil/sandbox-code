from __future__ import annotations

import dataclasses
import pathlib

from . import constants
from .helpers import SandboxError


@dataclasses.dataclass
class Mask:
    path: str
    is_dir: bool = True


def normalise_mask_paths(paths: list[str] | None) -> list[str]:
    """Validate workspace-relative mask paths and preserve order."""
    result: list[str] = []
    for raw in paths or []:
        item = str(raw).strip()
        if not item or item.startswith("~"):
            raise SandboxError(f"Invalid mask path: {raw!r}")
        path = pathlib.PurePosixPath(item)
        if path.is_absolute() or ".." in path.parts or path.as_posix() in ("", "."):
            raise SandboxError(
                f"Mask path must be workspace-relative and stay inside it: {raw!r}"
            )
        normalized = path.as_posix()
        if normalized not in result:
            result.append(normalized)
    return result


def mask_entries(workspace: pathlib.Path, paths: list[str]) -> list[Mask]:
    entries: list[Mask] = []
    for item in paths:
        target = workspace / item
        if target.is_dir():
            entries.append(Mask(item, is_dir=True))
        elif target.exists() or target.is_symlink():
            entries.append(Mask(item, is_dir=False))
        elif item == constants.DEFAULT_MASK:
            # Always hide .git, even before the repository has been created.
            entries.append(Mask(item, is_dir=True))
        else:
            raise SandboxError(f"Mask path does not exist: {item}")
    return entries

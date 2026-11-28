"""Helpers shared by the repository checks in tests/lint_*.py and tools/.

Standard library only. Nothing here is a test: unittest discovery collects
files named test*.py, so this module runs only when a check imports it.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import threading
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parent.parent

# Directories no check reads: version control, caches and build output.
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".mypy_cache", ".ruff_cache",
             ".pytest_cache", "build", "dist", "htmlcov"}


def tracked_files(root: Path = ROOT) -> list[str]:
    """The files `git add -A` would commit, as paths relative to the root.

    That is the tracked files plus the untracked ones .gitignore does not
    exclude, so a file created but not yet staged is checked too. A checkout
    without git falls back to walking the tree. An empty answer stays empty,
    and every check treats it as a failure: a check that read nothing passed
    nothing.
    """
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others",
             "--exclude-standard"],
            capture_output=True, text=True, timeout=30, check=True).stdout
        paths = sorted({p for p in out.split("\0") if p and (root / p).is_file()})
    except (OSError, subprocess.SubprocessError):
        paths = []
    if paths:
        return paths
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            found.append((Path(dirpath) / name).relative_to(root).as_posix())
    return sorted(found)


def read_texts(paths: list[str], root: Path = ROOT) -> dict[str, str]:
    """UTF-8 text by path. Binary and unreadable files are left out."""
    texts = {}
    for rel in paths:
        try:
            texts[rel] = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    return texts


def load_sfgeo(path: Path = ROOT / "sfgeo.py") -> ModuleType:
    """Import sfgeo.py by path, then put back the exception hooks it installs."""
    saved = sys.excepthook, threading.excepthook
    spec = importlib.util.spec_from_file_location("sfgeo_checked", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    finally:
        sys.excepthook, threading.excepthook = saved
    return module


def in_ci() -> bool:
    """True on a CI runner. GitHub Actions sets CI=true for every step."""
    return os.environ.get("CI", "").lower() in ("1", "true", "yes")


def report(name: str, problems: list[str], ok: str) -> int:
    """Print a check's findings in one format and return its exit code."""
    for problem in problems:
        print(f"{name}: FAIL  {problem}")
    if problems:
        print(f"{name}: {len(problems)} problem(s)")
        return 1
    print(f"{name}: OK    {ok}")
    return 0

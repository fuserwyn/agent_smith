"""Where the project lives on disk."""

from __future__ import annotations

from pathlib import Path


class ProjectPaths:
    ROOT = Path(__file__).resolve().parents[3]
    SRC = ROOT / "src"
    CONFIG = ROOT / "config"
    MOULINETTE = ROOT / "moulinette"
    UI_FILE = ROOT / "ui" / "index.html"
    ENV_FILE = ROOT / ".env"

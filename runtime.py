"""Paths shared by the local video companion.

The frozen exe and the development process both keep models and the access
token under LocalAppData, never inside the PyInstaller temp folder.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

HOST = "127.0.0.1"
PORT = 8790

PACKAGE_REVISION = "724fb5abbf5502583fb520898d45929e62f02c0b"
ARCHIVE_REPO = "supertone-oss-archive/supertonic-3"
ARCHIVE_REVISION = "aafc6e32416a594460b32413efc49d7fe4ce6d46"

ALLOWED_ORIGINS = {
    "http://localhost:30080",
    "http://127.0.0.1:30080",
    "https://sv.enjoydamul.kr",
    "https://www.enjoydamul.kr",
    "https://enjoydamul.kr",
}


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def data_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    root = Path(local) if local else Path.home() / "AppData" / "Local"
    path = root / "EnjoySoundValue"
    path.mkdir(parents=True, exist_ok=True)
    return path


def model_dir() -> Path:
    path = data_dir() / "supertonic-3"
    path.mkdir(parents=True, exist_ok=True)
    return path


def token_path() -> Path:
    return data_dir() / "companion-token"


def fonts_dir() -> Path:
    path = app_dir() / "fonts"
    path.mkdir(parents=True, exist_ok=True)
    return path


def tool_path(name: str) -> Path | None:
    local = app_dir() / f"{name}.exe"
    if local.exists():
        return local
    found = _which(name)
    return Path(found) if found else None


def _which(name: str) -> str | None:
    import shutil

    return shutil.which(name)

from __future__ import annotations

import sys
from pathlib import Path


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


ROOT_DIR = app_root()
CONFIG_DIR = ROOT_DIR / "config"
LOGS_DIR = ROOT_DIR / "logs"
TOOLS_DIR = ROOT_DIR / "tools"
DATA_DIR = ROOT_DIR / "data"
PRESETS_FILE = CONFIG_DIR / "presets.json"
SUMATRA_EXE = TOOLS_DIR / "SumatraPDF.exe"


def ensure_app_dirs() -> None:
    for path in (CONFIG_DIR, LOGS_DIR, TOOLS_DIR, DATA_DIR):
        path.mkdir(parents=True, exist_ok=True)
    if not PRESETS_FILE.exists():
        PRESETS_FILE.write_text("[]\n", encoding="utf-8")

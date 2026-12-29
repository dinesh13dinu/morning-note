"""JSON file store on the Sprite disk. Survives sleep and restart."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from morning_note.config import DATA_DIR

_lock = threading.Lock()


def ensure_data_dir() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "journals").mkdir(exist_ok=True)
    return DATA_DIR


def path_for(*parts: str) -> Path:
    ensure_data_dir()
    return DATA_DIR.joinpath(*parts)


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=True)
        handle.write("\n")
    tmp.replace(path)


def locked() -> threading.Lock:
    return _lock

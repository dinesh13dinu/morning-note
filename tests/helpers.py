"""Point the store at a temporary folder for each test."""

from __future__ import annotations

import tempfile
from pathlib import Path

from morning_note import config, store


class TempData:
    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name)

    def __enter__(self) -> Path:
        store.DATA_DIR = self.path
        config.DATA_DIR = self.path
        store.ensure_data_dir()
        return self.path

    def __exit__(self, *args: object) -> None:
        self._tmp.cleanup()

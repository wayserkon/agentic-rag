"""Runtime configuration management.

Thread-safe singleton that stores input_dir and output_dir.
Initial values come from environment variables; can be updated at runtime via API.
Optionally persists to a JSON file so settings survive restarts.
"""

import json
import logging
import os
import threading
from pathlib import Path

logger = logging.getLogger(__name__)

_CONFIG_FILE = "config.json"


def _default_input_dir() -> Path:
    return Path(os.environ.get("INPUT_DIR", "./data/input")).resolve()


def _default_output_dir() -> Path:
    return Path(os.environ.get("OUTPUT_DIR", "./data/output")).resolve()


class AppConfig:
    """Thread-safe application configuration."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._input_dir: Path = _default_input_dir()
        self._output_dir: Path = _default_output_dir()
        self._watcher_active: bool = False
        self._on_dirs_changed: list[callable] = []
        self._load_from_file()

    @property
    def input_dir(self) -> Path:
        with self._lock:
            return self._input_dir

    @property
    def output_dir(self) -> Path:
        with self._lock:
            return self._output_dir

    @property
    def watcher_active(self) -> bool:
        with self._lock:
            return self._watcher_active

    @watcher_active.setter
    def watcher_active(self, value: bool) -> None:
        with self._lock:
            self._watcher_active = value

    def on_dirs_changed(self, callback: callable) -> None:
        """Register a callback to be called when directories change."""
        with self._lock:
            self._on_dirs_changed.append(callback)

    def update(self, input_dir: str | None = None, output_dir: str | None = None) -> None:
        """Update directories and notify listeners."""
        changed = False
        with self._lock:
            if input_dir is not None:
                new_dir = Path(input_dir).resolve()
                if new_dir != self._input_dir:
                    self._input_dir = new_dir
                    changed = True
            if output_dir is not None:
                new_dir = Path(output_dir).resolve()
                if new_dir != self._output_dir:
                    self._output_dir = new_dir
                    changed = True
            callbacks = list(self._on_dirs_changed)

        if changed:
            self._ensure_dirs()
            self._save_to_file()
            for cb in callbacks:
                cb()

    def _ensure_dirs(self) -> None:
        with self._lock:
            self._input_dir.mkdir(parents=True, exist_ok=True)
            self._output_dir.mkdir(parents=True, exist_ok=True)

    def _config_path(self) -> Path:
        with self._lock:
            return self._output_dir.parent / _CONFIG_FILE

    def _save_to_file(self) -> None:
        try:
            path = self._config_path()
            with self._lock:
                data = {
                    "input_dir": str(self._input_dir),
                    "output_dir": str(self._output_dir),
                }
            path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            logger.warning("Failed to save config file", exc_info=True)

    def _load_from_file(self) -> None:
        try:
            path = self._config_path()
            if not path.exists():
                return
            data = json.loads(path.read_text(encoding="utf-8"))
            with self._lock:
                if "input_dir" in data:
                    self._input_dir = Path(data["input_dir"]).resolve()
                if "output_dir" in data:
                    self._output_dir = Path(data["output_dir"]).resolve()
            logger.info("Loaded config from %s", path)
        except Exception:
            logger.warning("Failed to load config file", exc_info=True)

    def as_dict(self) -> dict:
        with self._lock:
            return {
                "input_dir": str(self._input_dir),
                "output_dir": str(self._output_dir),
                "watcher_active": self._watcher_active,
            }


# Global singleton
config = AppConfig()

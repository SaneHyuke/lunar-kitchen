"""Persistent user settings for Lunar Kitchen."""
import json
import os
import tempfile
from copy import deepcopy
from pathlib import Path


DEFAULTS = {
    "theme": "dark",
    "language": "pt",
    "cache_enabled": True,
    "cache_ttl_hours": 24,
    "favorite_projects": [],
    "project_notes": {},
    "recent_projects": [],
}


class Config:
    def __init__(self, path=None):
        config_home = Path(
            os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
        )
        self.path = Path(path) if path is not None else config_home / "lunar-kitchen" / "config.json"
        self._values = DEFAULTS.copy()
        self._load()

    def _load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(data, dict):
            return
        for key, value in data.items():
            try:
                self._validate(key, value)
            except (KeyError, TypeError, ValueError):
                continue
            self._values[key] = value

    @staticmethod
    def _validate(key, value):
        if key == "theme":
            if value not in ("dark", "tech", "light"):
                raise ValueError("Theme must be 'dark', 'tech', or 'light'.")
        elif key == "language":
            if value not in ("pt", "en", "es"):
                raise ValueError("Language must be 'pt', 'en', or 'es'.")
        elif key == "cache_enabled":
            if not isinstance(value, bool):
                raise TypeError("cache_enabled must be a boolean.")
        elif key == "cache_ttl_hours":
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError("cache_ttl_hours must be an integer.")
            if not 1 <= value <= 720:
                raise ValueError("cache_ttl_hours must be between 1 and 720.")
        elif key in ("favorite_projects", "recent_projects"):
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise TypeError(f"{key} must be a list of strings.")
        elif key == "project_notes":
            if not isinstance(value, dict) or not all(
                isinstance(name, str) and isinstance(note, str)
                for name, note in value.items()
            ):
                raise TypeError("project_notes must map project names to text.")
        else:
            raise KeyError(f"Unknown setting: {key}")

    def get(self, key):
        return deepcopy(self._values[key])

    def set(self, key, value):
        self.update({key: value})

    def update(self, values):
        for key, value in values.items():
            self._validate(key, value)
        updated = {**self._values, **deepcopy(values)}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(
            prefix=f".{self.path.name}.", dir=self.path.parent
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as settings_file:
                json.dump(updated, settings_file, indent=2)
                settings_file.write("\n")
            os.replace(temporary, self.path)
        except OSError:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise
        self._values = updated


config = Config()

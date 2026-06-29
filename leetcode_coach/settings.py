from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILE = ROOT / "config" / "deepseek.example.json"
LEGACY_FILE = ROOT / "config" / "deepseek.json"
USER_FILE = ROOT / "user_data" / "settings.json"

DEFAULTS = {
    "account_name": "",
    "api_key": "",
    "base_url": "https://api.deepseek.com",
    "model": "deepseek-v4-flash",
    "temperature": 0.1,
    "timeout_seconds": 60,
    "proxy": "",
    "local_port": 8766,
}


def _read(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def load_settings() -> dict:
    settings = dict(DEFAULTS)
    settings.update(_read(DEFAULT_FILE))
    # Backward compatibility for the current local development copy.
    settings.update(_read(LEGACY_FILE))
    settings.update(_read(USER_FILE))
    try:
        settings["local_port"] = min(65535, max(1024, int(settings["local_port"])))
    except (TypeError, ValueError):
        settings["local_port"] = DEFAULTS["local_port"]
    return settings


def public_settings() -> dict:
    settings = load_settings()
    key = str(settings.pop("api_key", ""))
    settings["api_key_set"] = bool(key)
    settings["api_key_hint"] = f"••••{key[-4:]}" if len(key) >= 4 else ""
    return settings


def save_settings(changes: dict) -> dict:
    current = load_settings()
    allowed = {
        "account_name", "api_key", "base_url", "model", "proxy",
        "local_port", "temperature", "timeout_seconds",
    }
    for key in allowed:
        if key in changes:
            current[key] = changes[key]
    if changes.get("api_key") == "" and current.get("api_key"):
        # Blank input means keep the existing secret.
        current["api_key"] = load_settings().get("api_key", "")
    current["local_port"] = min(65535, max(1024, int(current["local_port"])))
    USER_FILE.parent.mkdir(exist_ok=True)
    temporary = USER_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(USER_FILE)
    return public_settings()

"""运行时设置：持久化到 data/settings.json，默认回退 config。"""
from __future__ import annotations

import json

from . import config

_DEFAULTS = {
    "whisper_model": config.WHISPER_MODEL,
    "whisper_language": config.WHISPER_LANGUAGE,
    "recording_retention_days": config.RECORDING_RETENTION_DAYS,
    "ai_summary_enabled": config.AI_SUMMARY_ENABLED,
    "ollama_base_url": config.OLLAMA_BASE_URL,
    "ollama_model": config.OLLAMA_MODEL,
    "openai_base_url": config.OPENAI_BASE_URL,
    "openai_api_key": config.OPENAI_API_KEY,
    "openai_model": config.OPENAI_MODEL,
    "compact_mode": False,
    "dark_mode": False,
}

_SETTINGS_PATH = config.DATA_DIR / "settings.json"


def load_settings() -> dict:
    """读取设置，缺失字段回退默认值。"""
    settings = dict(_DEFAULTS)
    try:
        data = json.loads(_SETTINGS_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            settings.update(data)
    except (OSError, ValueError):
        pass
    return settings


def save_settings(settings: dict) -> None:
    config.ensure_dirs()
    _SETTINGS_PATH.write_text(
        json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def settings_path():
    return _SETTINGS_PATH

"""Runtime configuration helpers for Webprobe ai.

Loads optional integration settings (currently OWASP ZAP) from the project
`.env` files without overriding deployment environment variables.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
BACKEND_ENV_PATH = BACKEND_DIR / ".env"
PROJECT_ENV_PATH = BACKEND_DIR.parent / ".env"

_env_loaded = False


def load_backend_env(*, force: bool = False) -> None:
    """Load backend/project `.env` files without overriding process env vars."""
    global _env_loaded
    if _env_loaded and not force:
        return
    for env_path in (BACKEND_ENV_PATH, PROJECT_ENV_PATH):
        if env_path.is_file():
            load_dotenv(dotenv_path=env_path, override=False)
    _env_loaded = True


@dataclass(frozen=True)
class ZapSettings:
    """Optional OWASP ZAP daemon connection settings. Never log or serialize `api_key`."""

    api_url: str | None = None
    api_key: str | None = field(default=None, repr=False)
    timeout_seconds: float = 90.0
    spider_max_duration_minutes: int = 1
    max_children: int = 25

    @property
    def is_configured(self) -> bool:
        return bool(self.api_url)

    def safe_status(self) -> dict[str, bool]:
        """Return non-sensitive configuration status only."""
        return {"configured": self.is_configured}


def _clean_env_value(name: str) -> str | None:
    raw = os.getenv(name)
    if raw is None:
        return None
    cleaned = raw.strip()
    return cleaned if cleaned else None


def get_zap_settings() -> ZapSettings:
    """Read optional OWASP ZAP daemon settings from `.env` or environment."""
    load_backend_env()
    api_url = _clean_env_value("ZAP_API_URL")
    if api_url:
        api_url = api_url.rstrip("/")

    timeout_raw = _clean_env_value("ZAP_TIMEOUT_SECONDS") or "90"
    try:
        timeout_seconds = max(10.0, min(600.0, float(timeout_raw)))
    except ValueError:
        timeout_seconds = 90.0

    max_children_raw = _clean_env_value("ZAP_MAX_CHILDREN") or "25"
    try:
        max_children = max(1, min(200, int(max_children_raw)))
    except ValueError:
        max_children = 25

    return ZapSettings(
        api_url=api_url,
        api_key=_clean_env_value("ZAP_API_KEY"),
        timeout_seconds=timeout_seconds,
        max_children=max_children,
    )

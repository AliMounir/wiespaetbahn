"""Konfiguration nur über Umgebungsvariablen (12-Factor). Keine Secrets im Code."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _list(name: str, default: str) -> list[str]:
    return [v.strip() for v in os.getenv(name, default).split(',') if v.strip()]


@dataclass(frozen=True)
class Settings:
    artifact_dir: Path = field(default_factory=lambda: Path(os.getenv('ARTIFACT_DIR', 'artifacts')))
    # Nur diese Websites dürfen die API aus dem Browser aufrufen.
    allowed_origins: list[str] = field(default_factory=lambda: _list('ALLOWED_ORIGINS', 'http://localhost:3000'))
    # Einfaches Limit pro Client und Minute. 0 schaltet es ab (z. B. in Tests).
    rate_limit_per_minute: int = field(default_factory=lambda: int(os.getenv('RATE_LIMIT_PER_MINUTE', '60')))
    # Wie weit nach dem Stichtag Prognosen erlaubt sind.
    max_days_ahead: int = field(default_factory=lambda: int(os.getenv('MAX_DAYS_AHEAD', '90')))

"""Lädt die API-Artefakte (Modell + Serving-Datenbank) aus einem GitHub-Release nach artifacts/.

Läuft als Build-Schritt auf Vercel ([tool.vercel.scripts] in pyproject.toml), geht aber auch lokal:
    python ml/fetch_artifacts.py                  # neuestes Release
    MODEL_RELEASE=model-2026-12-06 python ml/fetch_artifacts.py
Vorhandene Dateien bleiben unangetastet, außer mit --force oder auf Vercel (dort immer frisch).
Nur Standardbibliothek, damit es vor jeder Paketinstallation funktioniert.
"""
from __future__ import annotations

import os
import sys
import time
import urllib.request
from pathlib import Path

ASSETS = ['serving.duckdb', 'wsb-lgbm.txt', 'wsb-lgbm.json', 'metrics.json', 'bewertung.md']
TARGET = Path(__file__).resolve().parents[1] / 'artifacts'


def repo() -> str:
    owner, slug = os.getenv('VERCEL_GIT_REPO_OWNER'), os.getenv('VERCEL_GIT_REPO_SLUG')
    if owner and slug:
        return f'{owner}/{slug}'
    return os.getenv('GITHUB_REPOSITORY') or 'AliMounir/wiespaetbahn'


def url(name: str) -> str:
    tag = os.getenv('MODEL_RELEASE')
    base = f'https://github.com/{repo()}/releases'
    return f'{base}/download/{tag}/{name}' if tag else f'{base}/latest/download/{name}'


def download(name: str, attempts: int = 3) -> None:
    dest = TARGET / name
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(url(name), timeout=60) as r, open(dest.with_suffix('.part'), 'wb') as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            dest.with_suffix('.part').replace(dest)
            print(f'{name}: {dest.stat().st_size / 1e6:.1f} MB', flush=True)
            return
        except OSError as e:
            print(f'{name}: Versuch {attempt} fehlgeschlagen ({e})', flush=True)
            time.sleep(2 * attempt)
    raise SystemExit(f'{name} konnte nicht geladen werden: {url(name)}')


def main() -> None:
    force = '--force' in sys.argv or os.getenv('VERCEL') == '1'
    TARGET.mkdir(exist_ok=True)
    missing = [n for n in ASSETS if force or not (TARGET / n).exists()]
    print(f'Artefakte aus {repo()} ({os.getenv("MODEL_RELEASE") or "neuestes Release"}): '
          f'{len(missing)} von {len(ASSETS)} zu laden', flush=True)
    for name in missing:
        download(name)


if __name__ == '__main__':
    main()

"""Alle Monatsdateien laden, auf den Fernverkehr filtern und die Rohdatei wieder löschen.

Aufruf (aus dem Projektordner):
    uv run python -I ml/fetch_data.py              # alle Monate ab 07/2024 bis Vormonat
    uv run python -I ml/fetch_data.py 2026-12      # nur einzelne Monate (z. B. im monatlichen Job)

Ergebnis: data/interim/fv-YYYY-MM.parquet (~7 MB pro Monat). Bereits vorhandene Monate werden übersprungen.
Die Rohdateien (60–380 MB) werden nach dem Filtern gelöscht, außer mit --keep-raw.
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from wsb.data import RAW_DIR, download, filter_fv, interim_path, months


def process(month: str, keep_raw: bool) -> str:
    raw = RAW_DIR / f'data-{month}.parquet'
    if interim_path(month).exists() and not keep_raw:
        msg = 'schon da'
    else:  # mit --keep-raw wird die Rohdatei auch dann geholt, wenn der Fernverkehrs-Auszug schon existiert
        t0 = time.time()
        raw = download(month)
        mb = raw.stat().st_size / 1e6
        if interim_path(month).exists():
            msg = f'Rohdatei da ({mb:.0f} MB), Fernverkehr schon vorhanden'
        else:
            out = filter_fv(raw, month)
            msg = f'{mb:.0f} MB geladen → {out.stat().st_size / 1e6:.1f} MB Fernverkehr ({time.time() - t0:.0f} s)'
    if raw.exists() and not keep_raw:
        raw.unlink()
        msg += ', Rohdatei gelöscht'
    return msg


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    keep_raw = '--keep-raw' in sys.argv
    todo = args or months()
    print(f'{len(todo)} Monate: {todo[0]} … {todo[-1]}', flush=True)
    failed = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(process, m, keep_raw): m for m in todo}
        for fut in as_completed(futures):
            m = futures[fut]
            try:
                print(f'{m}: {fut.result()}', flush=True)
            except Exception as e:  # ein kaputter Monat soll die anderen nicht stoppen
                failed.append(m)
                print(f'{m}: FEHLER {type(e).__name__}: {e}', flush=True)
    print('Fertig.' if not failed else f'Fehlgeschlagen: {sorted(failed)}', flush=True)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()

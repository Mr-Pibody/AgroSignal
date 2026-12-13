#!/usr/bin/env python3
"""Construit une archive source propre et vérifie son intégrité."""
from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import sys

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT.parent / "AgroSignal-v1.0.0-livraison.zip"
EXCLUDED_DIRS = {
    ".git", ".venv", "venv", "node_modules", "dist", "build",
    "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache",
    ".vite", "coverage", "htmlcov", "test-results", "playwright-report",
}
EXCLUDED_FILES = {".env", ".DS_Store", "Thumbs.db", ".npmrc", ".pypirc", ".netrc", "credentials.json", "service-account.json", "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".tsbuildinfo", ".log", ".sqlite", ".sqlite3", ".db", ".dump", ".backup", ".zip", ".pem", ".key", ".p12", ".pfx", ".crt", ".cer", ".secret", ".asc", ".gpg", ".pgp", ".jks", ".keystore", ".der", ".p8"}

def should_exclude(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    if any(part in EXCLUDED_DIRS or part.endswith(".egg-info") for part in rel.parts):
        return True
    if path.name in EXCLUDED_FILES or path.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    if path.name.startswith(".env.") and path.name != ".env.example":
        return True
    return False

def main() -> int:
    files = [p for p in ROOT.rglob("*") if p.is_file() and not should_exclude(p)]
    if not files:
        print("Aucun fichier à archiver.", file=sys.stderr)
        return 2
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    if OUTPUT.exists():
        OUTPUT.unlink()
    with ZipFile(OUTPUT, "w", ZIP_DEFLATED, compresslevel=8) as zf:
        for path in sorted(files):
            zf.write(path, Path(ROOT.name) / path.relative_to(ROOT))
    with ZipFile(OUTPUT) as zf:
        bad = zf.testzip()
        names = zf.namelist()
        forbidden = [
            n for n in names
            if (
                Path(n).name in EXCLUDED_FILES
                or Path(n).suffix.lower() in EXCLUDED_SUFFIXES
                or (
                    Path(n).name.startswith(".env.")
                    and Path(n).name != ".env.example"
                )
                or any(part in EXCLUDED_DIRS for part in Path(n).parts)
            )
        ]
        if bad or forbidden:
            print(f"Archive invalide : bad={bad}, forbidden={forbidden}", file=sys.stderr)
            return 3
        print(f"Archive vérifiée : {OUTPUT}")
        print(f"Fichiers : {len(names)} | Taille : {OUTPUT.stat().st_size:,} octets")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())




"""Backup utility for HR Recruitment Copilot.

Creates a timestamped .zip containing a database backup and the storage directory.
Supports SQLite (file copy via sqlite3 backup API) and PostgreSQL (pg_dump).
"""

from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from zipfile import ZIP_DEFLATED, ZipFile


def _timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def _resolve_sqlite_path(database_url: str) -> Path:
    # Supports sqlite:///./data/hr_copilot.db and sqlite:////abs/path.db
    prefix = "sqlite:///"
    raw = database_url[len(prefix):] if database_url.startswith(prefix) else database_url
    path = Path(raw)
    if not path.is_absolute():
        # Resolve relative to project root (script's parent of scripts/)
        project_root = Path(__file__).resolve().parents[1]
        path = (project_root / path).resolve()
    return path


def _backup_sqlite(database_url: str, staging_dir: Path) -> Path:
    source = _resolve_sqlite_path(database_url)
    if not source.exists():
        raise FileNotFoundError(f"SQLite database not found: {source}")
    destination = staging_dir / source.name
    with sqlite3.connect(source) as src_conn:
        with sqlite3.connect(destination) as dst_conn:
            src_conn.backup(dst_conn)
    return destination


def _backup_postgres(database_url: str, staging_dir: Path) -> Path:
    destination = staging_dir / "postgres_dump.sql"
    cmd = ["pg_dump", "--dbname", database_url, "--file", str(destination), "--no-owner", "--no-privileges"]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise RuntimeError(
            "pg_dump tidak ditemukan di PATH. Instal PostgreSQL client tools untuk backup PostgreSQL."
        ) from exc
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "").strip()
        raise RuntimeError(f"pg_dump gagal: {stderr}") from exc
    return destination


def _copy_storage(storage_dir: Path, staging_dir: Path) -> Path | None:
    if not storage_dir.exists():
        return None
    target = staging_dir / "storage"
    shutil.copytree(storage_dir, target, dirs_exist_ok=True)
    return target


def _build_zip(staging_dir: Path, output_zip: Path) -> Path:
    output_zip.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output_zip, "w", compression=ZIP_DEFLATED) as zf:
        for path in sorted(staging_dir.rglob("*")):
            if path.is_file():
                zf.write(path, arcname=path.relative_to(staging_dir))
    return output_zip


def run_backup(*, database_url: str, storage_dir: str, output_dir: str, dry_run: bool = False) -> Path:
    output_dir_path = Path(output_dir)
    output_dir_path.mkdir(parents=True, exist_ok=True)
    stamp = _timestamp()
    output_zip = output_dir_path / f"hr-copilot-backup-{stamp}.zip"

    staging_dir = output_dir_path / f".staging-{stamp}"
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    try:
        parsed = urlparse(database_url)
        scheme = (parsed.scheme or "").lower()
        if scheme.startswith("sqlite"):
            db_artifact = _backup_sqlite(database_url, staging_dir)
        elif scheme.startswith("postgresql") or scheme.startswith("postgres"):
            db_artifact = _backup_postgres(database_url, staging_dir)
        else:
            raise ValueError(f"DATABASE_URL tidak didukung untuk backup: {database_url}")

        storage_path = Path(storage_dir)
        if not storage_path.is_absolute():
            project_root = Path(__file__).resolve().parents[1]
            storage_path = (project_root / storage_path).resolve()
        _copy_storage(storage_path, staging_dir)

        if dry_run:
            # Leave staging for inspection but do not create zip.
            print(f"[dry-run] staging: {staging_dir}")
            print(f"[dry-run] db: {db_artifact}")
            print(f"[dry-run] zip (not created): {output_zip}")
            return output_zip

        archive = _build_zip(staging_dir, output_zip)
        return archive
    finally:
        # Clean staging directory unless dry-run requested it to remain.
        if not dry_run and staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Backup HR Recruitment Copilot DB + storage into a zip archive.")
    parser.add_argument("--output-dir", default="./backups", help="Directory to write backup zip (default: ./backups)")
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL", "sqlite:///./data/hr_copilot.db"))
    parser.add_argument("--storage-dir", default=os.getenv("STORAGE_DIR", "./data/cv_files"))
    parser.add_argument("--dry-run", action="store_true", help="Prepare staging only; do not create zip")
    args = parser.parse_args(argv)

    try:
        archive = run_backup(
            database_url=args.database_url,
            storage_dir=args.storage_dir,
            output_dir=args.output_dir,
            dry_run=args.dry_run,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"Backup gagal: {exc}", file=sys.stderr)
        return 1

    if not args.dry_run:
        print(str(archive))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

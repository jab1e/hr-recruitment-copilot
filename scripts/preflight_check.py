"""Pre-flight Go-Live readiness check for HR Recruitment Copilot."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import sqlite3
import sys
from pathlib import Path
from urllib.parse import urlparse

from cryptography.fernet import Fernet


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        values[key.strip()] = val.strip().strip('"').strip("'")
    return values


def _verify_pbkdf2(password: str, password_hash: str) -> bool:
    try:
        salt_hex, digest_hex = password_hash.split("$", 1)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 200_000)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def _check_default_passwords_in_sqlite(db_path: Path) -> list[tuple[str, str]]:
    findings: list[tuple[str, str]] = []
    if not db_path.exists():
        findings.append(("WARN", f"DB SQLite belum ditemukan untuk pemeriksaan password default: {db_path}"))
        return findings

    defaults = {
        "hr@kantor.local": "hradmin123",
        "hm@kantor.local": "hm123456",
    }
    try:
        with sqlite3.connect(db_path) as conn:
            rows = conn.execute("SELECT email, password_hash FROM users").fetchall()
    except sqlite3.Error as exc:
        findings.append(("WARN", f"Gagal memeriksa tabel users pada SQLite: {exc}"))
        return findings

    for email, pw_hash in rows:
        default_pw = defaults.get(email)
        if default_pw and _verify_pbkdf2(default_pw, pw_hash):
            findings.append(("WARN", f"Akun {email} masih memakai password default."))
    return findings


def run_preflight(env_file: Path, *, check_db: bool = False) -> tuple[int, list[tuple[str, str]]]:
    findings: list[tuple[str, str]] = []
    if not env_file.exists():
        return 1, [("FAIL", f"File env tidak ditemukan: {env_file}")]

    env = _parse_env_file(env_file)

    app_env = env.get("APP_ENV", "").lower()
    if app_env != "production":
        findings.append(("FAIL", f"APP_ENV harus 'production' (saat ini: '{app_env or 'kosong'}')."))
    else:
        findings.append(("PASS", "APP_ENV=production."))

    secret = env.get("APP_SECRET_KEY", "")
    if (
        not secret
        or secret.startswith("dev-secret-")
        or secret.startswith("change-me-")
        or len(secret) < 32
    ):
        findings.append(("FAIL", "APP_SECRET_KEY kosong, memakai nilai default, atau kurang dari 32 karakter."))
    else:
        findings.append(("PASS", "APP_SECRET_KEY valid (>= 32 karakter)."))

    pii_key = env.get("PII_ENCRYPTION_KEY", "")
    if not pii_key:
        findings.append(("WARN", "PII_ENCRYPTION_KEY kosong (memakai kunci turunan dari APP_SECRET_KEY)."))
    else:
        try:
            Fernet(pii_key.encode("ascii"))
            findings.append(("PASS", "PII_ENCRYPTION_KEY valid."))
        except (ValueError, TypeError):
            findings.append(("FAIL", "PII_ENCRYPTION_KEY tidak valid (bukan Fernet key)."))

    db_url = env.get("DATABASE_URL", "")
    pg_password = env.get("POSTGRES_PASSWORD", "")
    if db_url.startswith("postgresql") or db_url.startswith("postgres"):
        parsed = urlparse(db_url)
        url_pw = parsed.password or ""
        if url_pw in ("hr_copilot_password", "change-me") or not pg_password or pg_password in (
            "hr_copilot_password",
            "change-me",
            "change-me-postgres-password",
        ):
            findings.append(("FAIL", "Password PostgreSQL kosong atau masih memakai nilai default."))
        else:
            findings.append(("PASS", "Konfigurasi password PostgreSQL aman."))

    cors = env.get("CORS_ORIGINS", "")
    if not cors:
        findings.append(("WARN", "CORS_ORIGINS kosong."))
    elif "localhost" in cors or "127.0.0.1" in cors:
        findings.append(("WARN", "CORS_ORIGINS masih mengandung localhost/127.0.0.1 di produksi."))
    else:
        findings.append(("PASS", "CORS_ORIGINS terkonfigurasi untuk domain produksi."))

    booking_url = env.get("PUBLIC_BOOKING_BASE_URL", "")
    if not booking_url.startswith("https://"):
        findings.append(("WARN", "PUBLIC_BOOKING_BASE_URL belum memakai https://."))
    else:
        findings.append(("PASS", "PUBLIC_BOOKING_BASE_URL sudah memakai https://."))

    if check_db and db_url.startswith("sqlite:///"):
        raw_path = db_url[len("sqlite:///"):]
        project_root = Path(__file__).resolve().parents[1]
        db_path = Path(raw_path)
        if not db_path.is_absolute():
            backend_candidate = (project_root / "backend" / db_path).resolve()
            db_path = backend_candidate if backend_candidate.exists() else (project_root / db_path).resolve()
        findings.extend(_check_default_passwords_in_sqlite(db_path))

    fail_count = sum(1 for level, _ in findings if level == "FAIL")
    return (1 if fail_count > 0 else 0), findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pemeriksaan kesiapan Go-Live HR Recruitment Copilot.")
    parser.add_argument("--env-file", default=".env", help="Path file .env (default: .env)")
    parser.add_argument("--check-db", action="store_true", help="Periksa password default pada DB SQLite jika ada")
    args = parser.parse_args(argv)

    exit_code, findings = run_preflight(Path(args.env_file), check_db=args.check_db)
    for level, message in findings:
        print(f"[{level}] {message}")

    passes = sum(1 for level, _ in findings if level == "PASS")
    warns = sum(1 for level, _ in findings if level == "WARN")
    fails = sum(1 for level, _ in findings if level == "FAIL")
    print(f"Ringkasan: {passes} PASS, {warns} WARN, {fails} FAIL")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

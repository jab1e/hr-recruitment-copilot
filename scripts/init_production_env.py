"""Generate a production .env file with strong cryptographic secrets."""

from __future__ import annotations

import argparse
import os
import secrets
import sys
from pathlib import Path

from cryptography.fernet import Fernet


def build_production_env(*, domain: str, db: str, ai_provider: str) -> str:
    clean_domain = domain.strip().removeprefix("https://").removeprefix("http://").rstrip("/")
    app_secret = secrets.token_urlsafe(48)
    pii_key = Fernet.generate_key().decode("ascii")
    pg_password = secrets.token_urlsafe(24)

    if db == "postgres":
        database_url = f"postgresql+psycopg://hr_copilot:{pg_password}@postgres:5432/hr_copilot"
    else:
        database_url = "sqlite:///./data/hr_copilot.db"

    lines = [
        "APP_ENV=production",
        f"DATABASE_URL={database_url}",
        f"POSTGRES_PASSWORD={pg_password}",
        "STORAGE_DIR=./data/cv_files",
        f"APP_SECRET_KEY={app_secret}",
        f"PII_ENCRYPTION_KEY={pii_key}",
        f"AI_PROVIDER={ai_provider}",
        "AI_BASE_URL=",
        "AI_API_KEY=",
        "AI_MODEL=gemini-2.5-flash",
        "DEFAULT_RETENTION_DAYS=90",
        "SMTP_HOST=",
        "SMTP_PORT=587",
        "SMTP_USER=",
        "SMTP_PASSWORD=",
        "SMTP_FROM=",
        f"CORS_ORIGINS=https://{clean_domain}",
        f"PUBLIC_BOOKING_BASE_URL=https://{clean_domain}/booking",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Buat file .env produksi dengan secret acak yang aman.")
    parser.add_argument("--output", default=".env", help="Path file output .env (default: .env)")
    parser.add_argument("--domain", default="hr.kantor.internal", help="Domain HTTPS internal kantor")
    parser.add_argument("--db", choices=("postgres", "sqlite"), default="postgres", help="Jenis database")
    parser.add_argument(
        "--ai-provider",
        choices=("mock", "gemini", "openai_compatible"),
        default="mock",
        help="Provider AI default",
    )
    parser.add_argument("--force", action="store_true", help="Timpa file output jika sudah ada")
    args = parser.parse_args(argv)

    output_path = Path(args.output)
    if output_path.exists() and not args.force:
        print(
            f"Gagal: {output_path} sudah ada. Gunakan --force untuk menimpa.",
            file=sys.stderr,
        )
        return 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    content = build_production_env(
        domain=args.domain,
        db=args.db,
        ai_provider=args.ai_provider,
    )
    output_path.write_text(content, encoding="utf-8")

    try:
        os.chmod(output_path, 0o600)
    except OSError:
        pass

    print(f"File konfigurasi produksi dibuat: {output_path}")
    print("Secret telah digenerate secara acak (tidak ditampilkan demi keamanan).")
    print("Langkah berikutnya:")
    print(f"  1. Jalankan: python scripts/preflight_check.py --env-file {output_path}")
    print("  2. Isi konfigurasi AI/SMTP jika diperlukan.")
    print("  3. Jalankan: docker compose up -d --build")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

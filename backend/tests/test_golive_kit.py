"""Tests for Office Go-Live config hardening, env generator, preflight, and backup rotation."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

from app.config import Settings, validate_production_security
from app.security import decrypt_pii, encrypt_pii, settings as app_settings


def _load_script(name: str):
    script_path = Path(__file__).resolve().parents[2] / "scripts" / name
    spec = importlib.util.spec_from_file_location(name.removesuffix(".py"), script_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_cors_origins_parses_csv_and_json(monkeypatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "https://hr.kantor.internal, https://hr2.kantor.internal ")
    cfg_csv = Settings()
    assert cfg_csv.CORS_ORIGINS == ["https://hr.kantor.internal", "https://hr2.kantor.internal"]

    monkeypatch.setenv("CORS_ORIGINS", '["https://a.local","https://b.local"]')
    cfg_json = Settings()
    assert cfg_json.CORS_ORIGINS == ["https://a.local", "https://b.local"]


def test_dedicated_pii_encryption_key_roundtrip_and_validation(monkeypatch) -> None:
    valid_key = Fernet.generate_key().decode("ascii")
    monkeypatch.setattr(app_settings, "PII_ENCRYPTION_KEY", valid_key)
    token = encrypt_pii("Budi Santoso")
    assert decrypt_pii(token) == "Budi Santoso"

    strong_secret = "a-very-strong-secret-key-with-32+chars!!"
    validate_production_security(
        Settings(APP_ENV="production", APP_SECRET_KEY=strong_secret, PII_ENCRYPTION_KEY=valid_key)
    )
    with pytest.raises(RuntimeError, match="PII_ENCRYPTION_KEY"):
        validate_production_security(
            Settings(APP_ENV="production", APP_SECRET_KEY=strong_secret, PII_ENCRYPTION_KEY="not-a-fernet-key")
        )


def test_init_production_env_and_preflight(tmp_path: Path) -> None:
    init_mod = _load_script("init_production_env.py")
    preflight_mod = _load_script("preflight_check.py")

    env_path = tmp_path / ".env.prod"
    assert init_mod.main(["--output", str(env_path), "--domain", "hr.kantor.internal"]) == 0
    assert env_path.exists()
    assert init_mod.main(["--output", str(env_path), "--domain", "hr.kantor.internal"]) == 1

    exit_code, findings = preflight_mod.run_preflight(env_path)
    assert exit_code == 0
    assert not any(level == "FAIL" for level, _ in findings)

    insecure_env = tmp_path / ".env.bad"
    insecure_env.write_text(
        "APP_ENV=development\nAPP_SECRET_KEY=short\nPII_ENCRYPTION_KEY=bad\n",
        encoding="utf-8",
    )
    bad_code, bad_findings = preflight_mod.run_preflight(insecure_env)
    assert bad_code == 1
    assert sum(1 for level, _ in bad_findings if level == "FAIL") >= 3


def test_backup_normalize_postgres_url_and_keep_last(tmp_path: Path) -> None:
    backup_mod = _load_script("backup_db.py")

    assert (
        backup_mod._normalize_postgres_url("postgresql+psycopg://u:p@db:5432/hr")
        == "postgresql://u:p@db:5432/hr"
    )
    assert (
        backup_mod._normalize_postgres_url("postgresql+psycopg2://u:p@db:5432/hr")
        == "postgresql://u:p@db:5432/hr"
    )
    assert (
        backup_mod._normalize_postgres_url("postgresql+asyncpg://u:p@db:5432/hr")
        == "postgresql://u:p@db:5432/hr"
    )

    for i in range(5):
        (tmp_path / f"hr-copilot-backup-2026120{i}-000000.zip").write_bytes(b"zip")
    removed = backup_mod._prune_old_backups(tmp_path, keep_last=2)
    assert len(removed) == 3
    remaining = sorted(p.name for p in tmp_path.glob("hr-copilot-backup-*.zip"))
    assert remaining == [
        "hr-copilot-backup-20261203-000000.zip",
        "hr-copilot-backup-20261204-000000.zip",
    ]


def test_build_user_manual_pdf_is_single_page(tmp_path: Path) -> None:
    import fitz

    mod = _load_script("build_user_manual_pdf.py")
    pdf_path = tmp_path / "manual.pdf"
    mod.build_user_manual_pdf(pdf_path)
    assert pdf_path.exists()
    with fitz.open(pdf_path) as doc:
        assert len(doc) == 1
        text = doc[0].get_text("text")
        assert "HR Recruitment & Operations Copilot" in text
        assert "HR Admin" in text
        assert "Hiring Manager" in text


def test_spa_static_serving_and_api_404_isolation(client) -> None:
    resp_api = client.get("/api/does-not-exist-endpoint")
    assert resp_api.status_code == 404
    assert "application/json" in resp_api.headers.get("content-type", "")

    resp_traversal = client.get("/../.env")
    assert "APP_SECRET_KEY=" not in resp_traversal.text

    frontend_index = Path(__file__).resolve().parents[2] / "frontend" / "dist" / "index.html"
    if frontend_index.is_file():
        resp_root = client.get("/")
        assert resp_root.status_code == 200
        assert "text/html" in resp_root.headers.get("content-type", "")

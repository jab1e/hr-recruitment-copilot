"""Integrasi notifikasi eksternal: email SMTP dan webhook (Slack / Google Chat / WA).

Semua teks yang dikirim ditulis dalam Bahasa Indonesia. Fungsi-fungsi di sini
sengaja tidak melempar exception ke pemanggil: kegagalan jaringan tidak boleh
mengganggu alur rekrutmen utama.
"""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage

import httpx
from sqlalchemy.orm import Session

from app.models import SystemSetting, utcnow

DEFAULT_WEBHOOK_EVENTS: list[str] = [
    "escalation",
    "burnout_high_risk",
    "onboarding_upload",
    "contract_reminder",
]


def load_notification_settings(db: Session) -> dict:
    """Gabungkan SystemSetting(notifications) dengan nilai default environment."""
    try:
        row = db.get(SystemSetting, "notifications")
        saved = dict((row.value_json if row and row.value_json else {}) or {})
    except Exception:  # noqa: BLE001 - pengaturan boleh belum ada.
        saved = {}

    events = saved.get("webhook_events")
    if events is None:
        events = os.getenv("WEBHOOK_EVENTS")
        if events:
            events = [part.strip() for part in str(events).split(",") if part.strip()]
        else:
            events = DEFAULT_WEBHOOK_EVENTS

    try:
        port = int(saved.get("smtp_port", os.getenv("SMTP_PORT", "587") or 587))
    except (TypeError, ValueError):
        port = 587

    return {
        "smtp_host": str(saved.get("smtp_host", os.getenv("SMTP_HOST", "")) or ""),
        "smtp_port": port,
        "smtp_user": str(saved.get("smtp_user", os.getenv("SMTP_USER", "")) or ""),
        "smtp_password": str(saved.get("smtp_password", os.getenv("SMTP_PASSWORD", "")) or ""),
        "smtp_from": str(saved.get("smtp_from", os.getenv("SMTP_FROM", "")) or ""),
        "public_booking_base_url": saved.get(
            "public_booking_base_url",
            os.getenv("PUBLIC_BOOKING_BASE_URL", "http://127.0.0.1:5173/booking"),
        ),
        "webhook_url": str(saved.get("webhook_url", os.getenv("WEBHOOK_URL", "")) or ""),
        "webhook_enabled": bool(saved.get("webhook_enabled", False)),
        "webhook_events": list(events),
    }


def send_test_email(db: Session, to_email: str) -> dict:
    """Kirim email tes Bahasa Indonesia via SMTP, atau catat sebagai simulasi."""
    config = load_notification_settings(db)
    host = str(config.get("smtp_host") or "").strip()
    from_address = str(config.get("smtp_from") or "").strip()
    port = int(config.get("smtp_port") or 587)
    user = str(config.get("smtp_user") or "").strip()
    password = str(config.get("smtp_password") or "").strip()

    if not host or not from_address:
        return {
            "ok": True,
            "channel": "smtp",
            "mode": "mock",
            "message": (
                "Mode simulasi: SMTP belum dikonfigurasi. "
                f"Email tes ke {to_email} dicatat."
            ),
        }

    message = EmailMessage()
    message["Subject"] = "Email Tes - HR Recruitment Copilot"
    message["From"] = from_address
    message["To"] = to_email
    message.set_content(
        "Halo,\n\n"
        "Ini adalah email tes dari HR Recruitment Copilot. "
        "Jika Anda menerima pesan ini, berarti konfigurasi SMTP sudah berfungsi dengan baik.\n\n"
        "Salam,\nTim HR"
    )

    try:
        with smtplib.SMTP(host, port, timeout=10) as client:
            if port == 587:
                client.starttls()
            if user and password:
                client.login(user, password)
            client.send_message(message)
    except Exception as exc:  # noqa: BLE001 - kegagalan jaringan tidak boleh memblokir.
        return {
            "ok": False,
            "channel": "smtp",
            "mode": "live",
            "message": f"Gagal mengirim email SMTP: {exc}",
        }

    return {
        "ok": True,
        "channel": "smtp",
        "mode": "live",
        "message": f"Email tes berhasil dikirim ke {to_email} melalui SMTP {host}:{port}.",
    }


def _webhook_payload(event_type: str, title: str, message: str, metadata: dict | None) -> dict:
    return {
        "text": f"[{title}] {message}",
        "event": event_type,
        "title": title,
        "message": message,
        "metadata": metadata or {},
        "timestamp": utcnow().isoformat(),
    }


def dispatch_webhook_event(
    db: Session,
    event_type: str,
    title: str,
    message: str,
    metadata: dict | None = None,
) -> dict:
    """Kirim notifikasi webhook bila event diaktifkan; selalu aman untuk pemanggil."""
    config = load_notification_settings(db)
    url = str(config.get("webhook_url") or "").strip()
    events = list(config.get("webhook_events") or [])

    if not config.get("webhook_enabled") or not url or event_type not in events:
        return {
            "ok": False,
            "channel": "webhook",
            "mode": "live",
            "message": "Webhook tidak aktif untuk event ini.",
            "skipped": True,
        }

    payload = _webhook_payload(event_type, title, message, metadata)
    try:
        response = httpx.post(url, json=payload, timeout=5.0)
        ok = 200 <= response.status_code < 300
        return {
            "ok": ok,
            "channel": "webhook",
            "mode": "live",
            "message": (
                "Notifikasi webhook berhasil dikirim."
                if ok
                else f"Webhook menolak permintaan (HTTP {response.status_code})."
            ),
            "status_code": response.status_code,
        }
    except Exception as exc:  # noqa: BLE001 - jangan pernah mengganggu alur utama.
        return {
            "ok": False,
            "channel": "webhook",
            "mode": "live",
            "message": f"Gagal mengirim webhook: {exc}",
        }


def send_test_webhook(db: Session) -> dict:
    """Kirim pesan tes ke webhook yang dikonfigurasi."""
    config = load_notification_settings(db)
    url = str(config.get("webhook_url") or "").strip()
    if not url:
        return {
            "ok": False,
            "channel": "webhook",
            "mode": "live",
            "message": "Webhook URL belum diisi.",
        }

    payload = _webhook_payload(
        "test",
        "Tes Webhook",
        "Ini adalah pesan tes dari HR Recruitment Copilot. "
        "Jika Anda menerimanya, integrasi webhook sudah berfungsi dengan baik.",
        {},
    )
    try:
        response = httpx.post(url, json=payload, timeout=5.0)
        ok = 200 <= response.status_code < 300
        return {
            "ok": ok,
            "channel": "webhook",
            "mode": "live",
            "message": (
                "Pesan tes webhook berhasil dikirim."
                if ok
                else f"Webhook menolak permintaan (HTTP {response.status_code})."
            ),
            "status_code": response.status_code,
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "channel": "webhook",
            "mode": "live",
            "message": f"Gagal mengirim webhook tes: {exc}",
        }


__all__ = [
    "DEFAULT_WEBHOOK_EVENTS",
    "dispatch_webhook_event",
    "load_notification_settings",
    "send_test_email",
    "send_test_webhook",
]

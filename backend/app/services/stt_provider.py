"""Adapter transkripsi audio: mock, Gemini, dan OpenAI-compatible."""

from __future__ import annotations

import base64
import mimetypes
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import SystemSetting


class STTProvider(ABC):
    """Antarmuka penyedia transkripsi audio."""

    provider_name: str = "base"

    @abstractmethod
    def transcribe(self, file_path: Path, mime_type: str | None) -> str:
        """Transkripsikan audio dan kembalikan teks berbahasa Indonesia."""


class MockSTTProvider(STTProvider):
    """Transkrip contoh berbahasa Indonesia untuk pengembangan lokal."""

    provider_name = "mock"

    def transcribe(self, file_path: Path, mime_type: str | None) -> str:
        return (
            "Pewawancara: Bisa ceritakan pengalaman Anda saat menangani proyek "
            "dengan tenggat waktu yang ketat?\n"
            "Kandidat: Pada proyek terakhir, saya menyusun prioritas bersama tim "
            "dan membagi pekerjaan menjadi beberapa tahap agar kemajuannya mudah "
            "dipantau.\n"
            "Pewawancara: Bagaimana Anda memastikan hasil pekerjaan tetap sesuai "
            "kebutuhan pengguna?\n"
            "Kandidat: Saya meminta masukan pengguna secara berkala, lalu "
            "menyesuaikan hasilnya berdasarkan masukan tersebut."
        )


class OpenAICompatibleSTTProvider(STTProvider):
    """Penyedia transkripsi dengan endpoint OpenAI-compatible."""

    provider_name = "openai_compatible"

    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model or "whisper-1"

    def transcribe(self, file_path: Path, mime_type: str | None) -> str:
        if not self.base_url:
            raise ValueError("Base URL transkripsi belum dikonfigurasi.")

        content_type = (
            mime_type
            or mimetypes.guess_type(file_path.name)[0]
            or "application/octet-stream"
        )
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        with file_path.open("rb") as audio_file:
            with httpx.Client(timeout=180.0) as client:
                response = client.post(
                    f"{self.base_url}/audio/transcriptions",
                    headers=headers,
                    data={"model": self.model, "language": "id"},
                    files={
                        "file": (file_path.name, audio_file, content_type),
                    },
                )
                response.raise_for_status()
                data: dict[str, Any] = response.json()

        transcript = data.get("text")
        if not isinstance(transcript, str) or not transcript.strip():
            raise ValueError("Penyedia transkripsi tidak mengembalikan teks.")
        return transcript.strip()


class GeminiSTTProvider(STTProvider):
    """Penyedia transkripsi audio melalui Gemini generateContent."""

    provider_name = "gemini"

    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model or "gemini-2.5-flash"

    def transcribe(self, file_path: Path, mime_type: str | None) -> str:
        if not self.api_key:
            raise ValueError("Kunci API Gemini belum dikonfigurasi.")

        content_type = (
            mime_type
            or mimetypes.guess_type(file_path.name)[0]
            or "audio/mpeg"
        )
        encoded_audio = base64.b64encode(file_path.read_bytes()).decode("ascii")
        prompt = (
            "Transkripsikan audio interview berikut secara akurat dalam Bahasa "
            "Indonesia. Jangan menambahkan informasi yang tidak terdengar. "
            "Pisahkan ucapan sebagai 'Pewawancara:' dan 'Kandidat:' bila "
            "pembicaranya dapat dibedakan. Kembalikan hanya teks transkrip."
        )
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                            "inline_data": {
                                "mime_type": content_type,
                                "data": encoded_audio,
                            }
                        },
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.1},
        }

        with httpx.Client(timeout=180.0) as client:
            response = client.post(
                url,
                params={"key": self.api_key},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

        try:
            parts = data["candidates"][0]["content"]["parts"]
            transcript = "\n".join(
                part["text"]
                for part in parts
                if isinstance(part, dict) and isinstance(part.get("text"), str)
            ).strip()
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError(
                "Gemini tidak mengembalikan transkrip yang dapat dibaca."
            ) from exc

        if not transcript:
            raise ValueError("Gemini mengembalikan transkrip kosong.")
        return transcript


def _load_stt_config(db: Session) -> dict[str, str]:
    saved = db.get(SystemSetting, "ai")
    overrides = (saved.value_json if saved else {}) or {}
    if not isinstance(overrides, dict):
        overrides = {}

    return {
        "provider": str(
            overrides.get("stt_provider")
            or overrides.get("provider")
            or settings.AI_PROVIDER
        ),
        "base_url": str(
            overrides.get("stt_base_url")
            or overrides.get("base_url")
            or settings.AI_BASE_URL
        ),
        "api_key": str(
            overrides.get("stt_api_key")
            or overrides.get("api_key")
            or settings.AI_API_KEY
        ),
        "model": str(
            overrides.get("stt_model")
            or overrides.get("model")
            or settings.AI_MODEL
        ),
    }


def get_stt_provider(db: Session) -> STTProvider:
    """Pilih penyedia transkripsi dari SystemSetting('ai') atau konfigurasi."""
    config = _load_stt_config(db)
    provider = config["provider"].strip().lower()

    if provider == "gemini":
        return GeminiSTTProvider(
            api_key=config["api_key"],
            model=config["model"],
        )
    if provider in {"openai_compatible", "openai"}:
        return OpenAICompatibleSTTProvider(
            base_url=config["base_url"],
            api_key=config["api_key"],
            model=config["model"],
        )
    return MockSTTProvider()

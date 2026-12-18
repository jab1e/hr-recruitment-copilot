"""Logika scorecard interview dan penyimpanan audio."""

from __future__ import annotations

from datetime import timedelta
from math import isfinite
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Interview, Rubric, SystemSetting, utcnow


ALLOWED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".webm", ".ogg"}
MAX_AUDIO_SIZE_BYTES = 50 * 1024 * 1024


def compute_scorecard_score(
    rubric: Rubric,
    scores: list[dict],
) -> tuple[float, str]:
    """Hitung skor berbobot 0–100 dan rekomendasi deterministik.

    Kriteria tanpa skor numerik yang valid tidak disertakan pada pembagi.
    """
    criteria: dict[tuple[str, str], float] = {}

    for category, items in (
        ("must_have", rubric.must_haves_json or []),
        ("nice_to_have", rubric.nice_to_haves_json or []),
    ):
        for item in items:
            if not isinstance(item, dict):
                continue

            criterion_id = str(item.get("id", ""))
            try:
                weight = float(item.get("weight", 0))
            except (TypeError, ValueError):
                continue

            if criterion_id and isfinite(weight) and weight > 0:
                criteria[(category, criterion_id)] = weight

    weighted_total = 0.0
    included_weight = 0.0

    for entry in scores or []:
        if not isinstance(entry, dict):
            continue

        criterion_id = str(entry.get("criterion_id", ""))
        category = str(entry.get("category", ""))
        key = (category, criterion_id)
        weight = criteria.get(key)

        if weight is None:
            # Kompatibilitas dengan data skor yang tidak menyimpan kategori.
            matches = [
                value
                for (stored_category, stored_id), value in criteria.items()
                if stored_id == criterion_id
            ]
            if len(matches) == 1:
                weight = matches[0]

        if weight is None:
            continue

        raw_score = entry.get("score")
        if isinstance(raw_score, bool):
            continue
        try:
            score = int(raw_score)
        except (TypeError, ValueError):
            continue

        if score < 1 or score > 5:
            continue

        weighted_total += weight * (score / 5.0)
        included_weight += weight

    overall_score = (
        round((weighted_total / included_weight) * 100.0, 2)
        if included_weight > 0
        else 0.0
    )

    if overall_score >= 80:
        recommendation = "strong_hire"
    elif overall_score >= 65:
        recommendation = "hire"
    elif overall_score >= 50:
        recommendation = "consider"
    else:
        recommendation = "do_not_proceed"

    return overall_score, recommendation


def _get_retention_days(db: Session) -> int:
    setting = db.get(SystemSetting, "retention")
    value = setting.value_json if setting else None

    if isinstance(value, dict):
        value = value.get("retention_days")
    if value is None:
        value = settings.DEFAULT_RETENTION_DAYS

    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return max(1, int(settings.DEFAULT_RETENTION_DAYS))


def save_interview_audio(
    db: Session,
    interview: Interview,
    filename: str,
    content: bytes,
) -> Path:
    """Validasi dan simpan audio interview ke STORAGE_DIR/interviews/<id>/."""
    safe_name = Path(filename.replace("\\", "/")).name
    extension = Path(safe_name).suffix.lower()

    if extension not in ALLOWED_AUDIO_EXTENSIONS:
        raise ValueError(
            "Format audio tidak didukung. Gunakan MP3, WAV, M4A, WEBM, atau OGG."
        )
    if len(content) > MAX_AUDIO_SIZE_BYTES:
        raise ValueError("Ukuran audio melebihi batas maksimum 50 MB.")
    if not interview.id:
        raise ValueError("Sesi interview harus disimpan sebelum audio diunggah.")

    interview_directory = (
        Path(settings.STORAGE_DIR) / "interviews" / str(interview.id)
    )
    interview_directory.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid4().hex}{extension}"
    storage_path = interview_directory / stored_name
    storage_path.write_bytes(content)

    interview.audio_filename = safe_name
    interview.audio_storage_path = str(storage_path)
    interview.audio_expires_at = utcnow() + timedelta(
        days=_get_retention_days(db)
    )
    interview.audio_purged_at = None

    return storage_path

"""DB-backed async batch worker with concurrency Semaphore and SSE progress broadcasting."""

from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from pathlib import Path
from typing import AsyncGenerator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import (
    BatchJob,
    BatchJobItem,
    BatchStatus,
    CVFile,
    Candidate,
    CandidateStage,
    Job,
    ParseStatus,
    Rubric,
    Screening,
)
from app.services.ai_provider import AIParseError, get_ai_provider
from app.services.parser import extract_text
from app.services.privacy import encrypt_pii_dict, extract_and_redact_pii
from app.services.scoring import compute_weighted_score

_batch_subscribers: dict[int, list[asyncio.Queue[str]]] = defaultdict(list)


def _broadcast(batch_id: int, payload: dict) -> None:
    msg = json.dumps(payload, ensure_ascii=False)
    for q in list(_batch_subscribers.get(batch_id, [])):
        try:
            q.put_nowait(msg)
        except asyncio.QueueFull:
            pass


async def subscribe_batch_events(batch_id: int) -> AsyncGenerator[str, None]:
    q: asyncio.Queue[str] = asyncio.Queue(maxsize=100)
    _batch_subscribers[batch_id].append(q)
    try:
        while True:
            data = await q.get()
            yield f"data: {data}\n\n"
            parsed = json.loads(data)
            if parsed.get("status") in {BatchStatus.COMPLETED, BatchStatus.COMPLETED_WITH_ERRORS}:
                break
    finally:
        if q in _batch_subscribers.get(batch_id, []):
            _batch_subscribers[batch_id].remove(q)


def process_single_candidate(db: Session, candidate_id: int) -> Screening:
    """Parse, redact PII, score via AI, and persist Screening for a single candidate."""
    cand = db.get(Candidate, candidate_id)
    if cand is None:
        raise ValueError(f"Candidate {candidate_id} not found")
    job = db.get(Job, cand.job_id)
    rubric = db.scalar(
        select(Rubric).where(Rubric.job_id == cand.job_id).order_by(Rubric.version.desc()).limit(1)
    )
    if rubric is None:
        raise ValueError("Rubrik belum tersedia untuk lowongan ini")
    cv_file = db.scalar(
        select(CVFile).where(CVFile.candidate_id == cand.id).order_by(CVFile.id.desc()).limit(1)
    )
    if cv_file is None or not cv_file.storage_path:
        raise ValueError("File CV tidak ditemukan")

    parse_res = extract_text(Path(cv_file.storage_path), cv_file.mime_type)
    cv_file.ocr_text = parse_res.text

    if parse_res.needs_manual_check:
        screening = Screening(
            candidate_id=cand.id,
            rubric_id=rubric.id,
            parse_status=ParseStatus.NEEDS_MANUAL_CHECK,
            error_message=parse_res.reason,
        )
        db.add(screening)
        db.commit()
        db.refresh(screening)
        return screening

    pii_dict, redacted_text = extract_and_redact_pii(parse_res.text)
    cand.pii_vault_encrypted_json = encrypt_pii_dict(pii_dict)

    provider = get_ai_provider(db)
    try:
        ai_out = provider.score_cv(redacted_text, rubric, job.title if job else "")
    except AIParseError as exc:
        screening = Screening(
            candidate_id=cand.id,
            rubric_id=rubric.id,
            provider_used=provider.provider_name,
            parse_status=ParseStatus.PARSE_ERROR,
            error_message=str(exc),
        )
        db.add(screening)
        db.commit()
        db.refresh(screening)
        return screening

    scored = compute_weighted_score(rubric, ai_out)
    cand.parsed_profile_json = ai_out.parsed_profile
    if cand.stage == CandidateStage.NEW:
        cand.stage = CandidateStage.SCREENED

    screening = Screening(
        candidate_id=cand.id,
        rubric_id=rubric.id,
        provider_used=provider.provider_name,
        criteria_scores_json=scored["criteria_scores_json"],
        weighted_score=scored["weighted_score"],
        match_tier=scored["match_tier"],
        gap_summary_id=ai_out.gap_summary_id,
        suggested_questions_json=ai_out.suggested_questions,
        parse_status=ParseStatus.COMPLETED,
    )
    db.add(screening)
    db.commit()
    db.refresh(screening)
    return screening


def process_batch_sync(db: Session, batch_id: int) -> BatchJob:
    """Process all pending items in a BatchJob synchronously (used by worker & tests)."""
    batch = db.get(BatchJob, batch_id)
    if batch is None:
        raise ValueError(f"Batch {batch_id} not found")

    batch.status = BatchStatus.PROCESSING
    db.commit()

    items = list(
        db.scalars(
            select(BatchJobItem).where(
                BatchJobItem.batch_id == batch_id,
                BatchJobItem.status == ParseStatus.PENDING,
            )
        )
    )
    for item in items:
        if item.candidate_id is None:
            continue
        try:
            screening = process_single_candidate(db, item.candidate_id)
            item.status = screening.parse_status
            item.message = screening.error_message
            if screening.parse_status in {ParseStatus.PARSE_ERROR, ParseStatus.NEEDS_MANUAL_CHECK}:
                batch.failed_files += 1
        except Exception as exc:  # noqa: BLE001
            item.status = ParseStatus.PARSE_ERROR
            item.message = str(exc)
            batch.failed_files += 1
        batch.processed_files += 1
        db.commit()
        _broadcast(
            batch_id,
            {
                "batch_id": batch_id,
                "status": batch.status,
                "total_files": batch.total_files,
                "processed_files": batch.processed_files,
                "failed_files": batch.failed_files,
                "skipped_duplicates": batch.skipped_duplicates,
            },
        )

    batch.status = (
        BatchStatus.COMPLETED_WITH_ERRORS if batch.failed_files > 0 else BatchStatus.COMPLETED
    )
    db.commit()
    db.refresh(batch)
    _broadcast(
        batch_id,
        {
            "batch_id": batch_id,
            "status": batch.status,
            "total_files": batch.total_files,
            "processed_files": batch.processed_files,
            "failed_files": batch.failed_files,
            "skipped_duplicates": batch.skipped_duplicates,
        },
    )
    return batch


async def run_batch_async(batch_id: int) -> None:
    """Run batch processing in a worker thread bounded by provider concurrency Semaphore."""
    with SessionLocal() as db:
        provider = get_ai_provider(db)
        limit = (
            settings.MAX_CONCURRENCY_CLOUD
            if provider.provider_name == "gemini"
            else settings.MAX_CONCURRENCY_LOCAL
        )
    sem = asyncio.Semaphore(max(1, limit))
    async with sem:
        await asyncio.to_thread(_run_batch_in_thread, batch_id)


def _run_batch_in_thread(batch_id: int) -> None:
    with SessionLocal() as db:
        process_batch_sync(db, batch_id)

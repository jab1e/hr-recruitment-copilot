"""Tests for deterministic scoring, zip-slip protection, SHA-256 dedup, and AI retry."""

import io
import zipfile

from sqlalchemy.orm import Session

from app.models import MatchTier, ParseStatus, Rubric
from app.services.ai_provider import CVScoringAIOutput, CriterionScoreAI, parse_json_with_retry, AIParseError
from app.services.ingestion import UploadIngestionAdapter, ingest_uploads
from app.services.scoring import compute_weighted_score
from app.services.worker import process_batch_sync


def test_deterministic_weighted_scoring_and_no_auto_reject() -> None:
    rubric = Rubric(
        job_id=1,
        must_haves_json=[{"id": "mh_1", "label": "Python", "weight": 60.0}],
        nice_to_haves_json=[{"id": "nh_1", "label": "Docker", "weight": 40.0}],
    )
    ai_out = CVScoringAIOutput(
        criteria_scores=[
            CriterionScoreAI(
                criterion_id="mh_1",
                category="must_have",
                status="met",
                evidence_quote="4 tahun Python",
                reasoning_id="Cocok",
            ),
            CriterionScoreAI(
                criterion_id="nh_1",
                category="nice_to_have",
                score=5,
                evidence_quote="Menggunakan Docker di produksi",
                reasoning_id="Sangat baik",
            ),
        ],
        gap_summary_id="Kandidat kuat.",
        suggested_questions=["Ceritakan pengalaman Docker Anda."],
    )
    res = compute_weighted_score(rubric, ai_out)
    assert res["weighted_score"] == 100.0
    assert res["match_tier"] == MatchTier.STRONG_MATCH

    # Low score maps to needs_review, never auto_reject
    ai_low = CVScoringAIOutput(
        criteria_scores=[
            CriterionScoreAI(
                criterion_id="mh_1",
                category="must_have",
                status="not_found",
                evidence_quote="",
                reasoning_id="Tidak ada",
            ),
            CriterionScoreAI(
                criterion_id="nh_1",
                category="nice_to_have",
                score=1,
                evidence_quote="",
                reasoning_id="Tidak ada",
            ),
        ],
        gap_summary_id="Perlu review.",
        suggested_questions=[],
    )
    res_low = compute_weighted_score(rubric, ai_low)
    assert res_low["weighted_score"] == 8.0
    assert res_low["match_tier"] == MatchTier.NEEDS_REVIEW
    assert res_low["criteria_scores_json"][0]["evidence_quote"] == "Tidak ditemukan di CV"


def test_zip_slip_blocked_dedup_and_non_cv_flagged(db_session: Session) -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../../evil.txt", "malicious")
        zf.writestr("valid_cv.txt", "Siti Aminah\nPengalaman 5 tahun HRBP dan rekrutmen.")
        zf.writestr("short.txt", "hi")
    zip_bytes = buf.getvalue()

    adapter = UploadIngestionAdapter()
    valid, rejected = adapter.collect([("archive.zip", zip_bytes)])
    assert len(rejected) == 1
    assert "zip-slip" in rejected[0][1].lower()
    assert len(valid) == 2

    # Create job + rubric for ingestion test
    from app.models import Job
    job = Job(title="HRBP")
    db_session.add(job)
    db_session.flush()
    db_session.add(Rubric(job_id=job.id, must_haves_json=[{"id": "mh_1", "label": "HR", "weight": 100}], nice_to_haves_json=[]))
    db_session.commit()

    b1 = ingest_uploads(db_session, job.id, [("valid_cv.txt", b"Siti Aminah\nPengalaman 5 tahun HRBP dan rekrutmen."), ("short.txt", b"hi")])
    process_batch_sync(db_session, b1.id)
    assert b1.failed_files == 1  # short.txt flagged needs_manual_check

    # Duplicate upload skipped
    b2 = ingest_uploads(db_session, job.id, [("valid_cv_copy.txt", b"Siti Aminah\nPengalaman 5 tahun HRBP dan rekrutmen.")])
    assert b2.skipped_duplicates == 1


def test_ai_provider_self_healing_retry() -> None:
    calls = {"n": 0}

    def _flaky(repair: str | None) -> str:
        calls["n"] += 1
        if calls["n"] == 1:
            return "{bad json"
        return '{"criteria_scores": [], "gap_summary_id": "OK", "suggested_questions": [], "parsed_profile": {}}'

    out = parse_json_with_retry(_flaky, CVScoringAIOutput)
    assert out.gap_summary_id == "OK"
    assert calls["n"] == 2

    # Fails after 1x retry
    try:
        parse_json_with_retry(lambda _: "not json", CVScoringAIOutput)
        assert False, "Expected AIParseError"
    except AIParseError:
        pass

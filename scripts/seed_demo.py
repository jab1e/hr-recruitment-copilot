"""1-click demo data seeder for HR Recruitment & Operations Copilot."""

from __future__ import annotations

import argparse
import sys
from datetime import timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import Session  # noqa: E402

from app.database import SessionLocal, init_db  # noqa: E402
from app.models import (  # noqa: E402
    AttendanceReport,
    AvailabilitySlot,
    Candidate,
    CandidateStage,
    Employee,
    FeedbackReviewDraft,
    HRLetter,
    Interview,
    Job,
    JobStatus,
    LeaveRequest,
    MatchTier,
    OnboardingCase,
    OnboardingDocument,
    PolicyChunk,
    PolicyDocument,
    Rubric,
    RubricStatus,
    ScheduleInvite,
    Scorecard,
    Screening,
    SurveyAnalysis,
    User,
    utcnow,
)
from app.routers.auth import seed_default_users  # noqa: E402


def seed_demo_data(db: Session, reset: bool = False) -> dict[str, int]:
    """Seed realistic Indonesian demo records across all HR modules."""
    seed_default_users(db)

    existing = db.query(Job).filter(Job.title == "Senior Backend Engineer").first()
    if existing and not reset:
        return {"skipped": 1}

    hr_user = db.query(User).filter(User.email == "hr@kantor.local").first()
    hm_user = db.query(User).filter(User.email == "hm@kantor.local").first()
    if not hr_user:
        raise RuntimeError("Default HR user hr@kantor.local not found.")

    if reset and existing:
        db.query(Scorecard).delete()
        db.query(ScheduleInvite).delete()
        db.query(AvailabilitySlot).delete()
        db.query(Interview).delete()
        db.query(Screening).delete()
        db.query(Candidate).delete()
        db.query(Rubric).delete()
        db.query(Job).delete()
        db.query(HRLetter).delete()
        db.query(PolicyChunk).delete()
        db.query(PolicyDocument).delete()
        db.query(OnboardingDocument).delete()
        db.query(OnboardingCase).delete()
        db.query(SurveyAnalysis).delete()
        db.query(FeedbackReviewDraft).delete()
        db.query(AttendanceReport).delete()
        db.query(LeaveRequest).delete()
        db.query(Employee).delete()
        db.commit()

    now = utcnow()

    job_be = Job(
        title="Senior Backend Engineer",
        department="Engineering",
        level="Senior",
        jd_markdown="Membangun API Python/FastAPI yang andal, aman, dan terukur untuk platform internal.",
        status=JobStatus.OPEN,
        blind_screening_default=True,
        created_by=hr_user.id,
        assigned_hm_id=hm_user.id if hm_user else None,
    )
    job_hr = Job(
        title="People Operations Specialist",
        department="Human Resources",
        level="Mid-Level",
        jd_markdown="Mengelola onboarding karyawan baru, administrasi surat HR, dan kepatuhan UU PDP.",
        status=JobStatus.OPEN,
        blind_screening_default=True,
        created_by=hr_user.id,
        assigned_hm_id=None,
    )
    db.add_all([job_be, job_hr])
    db.flush()

    rubric_be = Rubric(
        job_id=job_be.id,
        version=1,
        must_haves_json=[
            {"id": "mh_py", "label": "Pengalaman Python & FastAPI >= 3 tahun", "weight": 40},
            {"id": "mh_db", "label": "Desain database relasional (PostgreSQL/SQL)", "weight": 30},
        ],
        nice_to_haves_json=[
            {"id": "nth_docker", "label": "Docker & CI/CD", "weight": 30},
        ],
        interview_questions_json=[
            "Ceritakan arsitektur API tersulit yang pernah Anda rancang."
        ],
        status="approved",
    )
    rubric_hr = Rubric(
        job_id=job_hr.id,
        version=1,
        must_haves_json=[
            {"id": "mh_ops", "label": "Administrasi HR & ketenagakerjaan Indonesia", "weight": 50},
        ],
        nice_to_haves_json=[
            {"id": "nth_hris", "label": "Pengalaman menggunakan HRIS", "weight": 50},
        ],
        interview_questions_json=[
            "Bagaimana Anda menjaga kerahasiaan data pribadi karyawan?"
        ],
        status="approved",
    )
    db.add_all([rubric_be, rubric_hr])
    db.flush()

    candidates_data = [
        (job_be.id, "K-DEMO-01", CandidateStage.OFFER, MatchTier.STRONG_MATCH, 92.0),
        (job_be.id, "K-DEMO-02", CandidateStage.INTERVIEW, MatchTier.STRONG_MATCH, 86.0),
        (job_be.id, "K-DEMO-03", CandidateStage.SHORTLISTED, MatchTier.POTENTIAL, 74.0),
        (job_be.id, "K-DEMO-04", CandidateStage.SCREENED, MatchTier.NEEDS_REVIEW, 58.0),
        (job_hr.id, "K-DEMO-05", CandidateStage.NEW, MatchTier.POTENTIAL, 71.0),
    ]
    created_candidates: list[Candidate] = []
    for job_id, code, stage, tier, score in candidates_data:
        cand = Candidate(job_id=job_id, anon_code=code, stage=stage)
        db.add(cand)
        db.flush()
        created_candidates.append(cand)
        db.add(
            Screening(
                candidate_id=cand.id,
                rubric_id=rubric_be.id if job_id == job_be.id else rubric_hr.id,
                weighted_score=score,
                match_tier=tier,
                gap_summary_id=f"Ringkasan demo untuk {code} dengan skor {score}%.",
                criteria_scores_json=[],
                suggested_questions_json=["Jelaskan pengalaman proyek terbaru Anda."],
                provider_used="demo",
            )
        )

    interview = Interview(
        job_id=job_be.id,
        candidate_id=created_candidates[1].id,
        scheduled_at=now + timedelta(days=1),
        status="completed",
        transcript_text="Kandidat menjelaskan pengalaman membangun microservice FastAPI dan optimasi query PostgreSQL.",
    )
    db.add(interview)
    db.flush()

    db.add(
        Scorecard(
            interview_id=interview.id,
            rubric_id=rubric_be.id,
            scores_json=[
                {"criterion_id": "mh_py", "label": "Python & FastAPI", "score": 5, "notes_id": "Sangat kuat."}
            ],
            overall_notes="Direkomendasikan lanjut ke tahap offering.",
            overall_score=4.5,
            recommendation="strong_yes",
            status="finalized",
            provider_used="demo",
            finalized_by=hr_user.id,
            finalized_at=now,
        )
    )

    slot1 = AvailabilitySlot(
        job_id=job_be.id,
        interviewer_id=hm_user.id if hm_user else hr_user.id,
        start_time=now + timedelta(days=2, hours=2),
        end_time=now + timedelta(days=2, hours=3),
        is_booked=False,
    )
    slot2 = AvailabilitySlot(
        job_id=job_be.id,
        interviewer_id=hm_user.id if hm_user else hr_user.id,
        start_time=now + timedelta(days=3, hours=2),
        end_time=now + timedelta(days=3, hours=3),
        is_booked=False,
    )
    db.add_all([slot1, slot2])
    db.flush()

    db.add(
        ScheduleInvite(
            job_id=job_be.id,
            candidate_id=created_candidates[2].id,
            token="demo-booking-token-01",
            channel="email",
            status="escalated",
            followup_count=2,
            escalation_reason="Kandidat menanyakan kisaran gaji sebelum memilih jadwal.",
        )
    )

    db.add(
        HRLetter(
            letter_type="offering",
            letter_number="001/HR/DEMO/2026",
            candidate_id=created_candidates[0].id,
            job_id=job_be.id,
            recipient_name="Budi Santoso",
            position_title="Senior Backend Engineer",
            department="Engineering",
            start_date="2027-01-04",
            salary_idr=22000000,
            payload_json={"demo": True},
            rendered_markdown=(
                "## Surat Penawaran Kerja (Offering Letter)\n\n"
                "Nomor: 001/HR/DEMO/2026\n\n"
                "Kepada Yth. **Budi Santoso**,\n\n"
                "Kami dengan senang hati menawarkan posisi **Senior Backend Engineer** "
                "di departemen **Engineering** mulai **2027-01-04**."
            ),
            created_by=hr_user.id,
        )
    )

    policy = PolicyDocument(
        title="Peraturan Perusahaan — Cuti & Lembur",
        category="Cuti & Waktu Kerja",
        original_filename="peraturan_cuti_lembur_demo.txt",
        file_hash="demo_hash_policy_001",
        storage_path="data/policies/demo.txt",
        chunk_count=2,
        uploaded_by=hr_user.id,
    )
    db.add(policy)
    db.flush()
    db.add_all([
        PolicyChunk(
            document_id=policy.id,
            chunk_index=0,
            section_label="Pasal 1 - Cuti Tahunan",
            content_text="Karyawan tetap berhak atas 12 hari cuti tahunan setelah bekerja 12 bulan berturut-turut.",
        ),
        PolicyChunk(
            document_id=policy.id,
            chunk_index=1,
            section_label="Pasal 2 - Lembur",
            content_text="Kerja lembur harus mendapat persetujuan tertulis atasan langsung dan dihitung sesuai aturan ketenagakerjaan.",
        ),
    ])

    onboarding = OnboardingCase(
        candidate_id=created_candidates[0].id,
        job_id=job_be.id,
        employee_name="Budi Santoso",
        position_title="Senior Backend Engineer",
        start_date="2027-01-04",
        portal_token="demo-onboarding-token-01",
        status="pending_docs",
        milestones_json=[
            {"label": "Akun email & akses repositori", "done": False},
            {"label": "Orientasi budaya & keamanan data", "done": False},
        ],
        created_by=hr_user.id,
    )
    db.add(onboarding)
    db.flush()
    db.add_all([
        OnboardingDocument(
            case_id=onboarding.id,
            doc_type="ktp",
            label="Scan KTP",
            is_required=True,
            status="missing",
            expires_at=now + timedelta(days=90),
        ),
        OnboardingDocument(
            case_id=onboarding.id,
            doc_type="npwp",
            label="Scan NPWP",
            is_required=True,
            status="missing",
            expires_at=now + timedelta(days=90),
        ),
        OnboardingDocument(
            case_id=onboarding.id,
            doc_type="ijazah",
            label="Ijazah Terakhir",
            is_required=True,
            status="missing",
            expires_at=now + timedelta(days=90),
        ),
    ])

    db.add(
        SurveyAnalysis(
            title="Survei Keterlibatan Karyawan Q4 2026 (Demo)",
            survey_type="engagement",
            original_filename="survey_demo_q4.csv",
            total_responses=12,
            sentiment_breakdown_json={"positive": 7, "neutral": 3, "negative": 2},
            themes_json=[
                {"theme": "Kolaborasi Tim", "count": 6, "sentiment": "positive", "sample_quotes": ["Tim solid."]},
                {"theme": "Beban Kerja", "count": 2, "sentiment": "negative", "sample_quotes": ["Lembur meningkat akhir kuartal."]},
            ],
            division_breakdown_json=[
                {"division": "Engineering", "count": 6, "avg_score": 3.8, "negative_count": 2},
                {"division": "Operations", "count": 6, "avg_score": 4.3, "negative_count": 0},
            ],
            actionable_insights_json=["Tinjau pembagian beban sprint pada tim Engineering."],
            summary_id="Tingkat keterlibatan umum positif dengan catatan beban kerja di Engineering.",
            provider_used="demo",
            created_by=hr_user.id,
        )
    )

    db.add(
        FeedbackReviewDraft(
            employee_name="Sari Wulandari",
            department="Product",
            review_period="Q4 2026",
            mode="feedback_polish",
            raw_notes="Cepat belajar tetapi dokumentasi kadang terlambat.",
            polished_feedback_id="Sari menunjukkan kemampuan belajar cepat; disarankan menetapkan jadwal dokumentasi rutin setiap akhir sprint.",
            bias_flags_json=[],
            suggested_okrs_json=[],
            provider_used="demo",
            created_by=hr_user.id,
        )
    )

    db.add(
        AttendanceReport(
            title="Analisis Absensi November 2026 (Demo)",
            period_label="November 2026",
            original_filename="attendance_nov_demo.csv",
            total_employees=10,
            total_records=220,
            anomalies_count=2,
            high_risk_count=1,
            anomalies_json=[
                {
                    "employee_name": "Andi Pratama",
                    "division": "Engineering",
                    "late_count": 1,
                    "total_overtime_hours": 34.0,
                    "absence_days": 0,
                    "risk_level": "high",
                    "flags": ["Lembur tinggi (>= 30 jam)"],
                },
                {
                    "employee_name": "Rina Kusuma",
                    "division": "Marketing",
                    "late_count": 4,
                    "total_overtime_hours": 2.0,
                    "absence_days": 0,
                    "risk_level": "medium",
                    "flags": ["Keterlambatan berulang (>= 3x)"],
                },
            ],
            summary_id="Terdeteksi 1 risiko burnout tinggi pada tim Engineering.",
            created_by=hr_user.id,
        )
    )

    emp1 = Employee(
        employee_code="EMP-001",
        onboarding_case_id=onboarding.id,
        full_name="Budi Santoso",
        email="budi.demo@kantor.local",
        position_title="Senior Backend Engineer",
        department="Engineering",
        employment_type="pkwt",
        status="active",
        start_date=(now - timedelta(days=360)).date().isoformat(),
        contract_end_date=(now + timedelta(days=5)).date().isoformat(),
        annual_leave_quota=12,
        manager_id=hm_user.id if hm_user else None,
        created_by=hr_user.id,
    )
    emp2 = Employee(
        employee_code="EMP-002",
        full_name="Sari Wulandari",
        email="sari.demo@kantor.local",
        position_title="Product Manager",
        department="Product",
        employment_type="pkwtt",
        status="active",
        start_date=(now - timedelta(days=400)).date().isoformat(),
        annual_leave_quota=12,
        created_by=hr_user.id,
    )
    db.add_all([emp1, emp2])
    db.flush()

    db.add(
        LeaveRequest(
            employee_id=emp1.id,
            leave_type="annual",
            start_date=(now + timedelta(days=7)).date().isoformat(),
            end_date=(now + timedelta(days=9)).date().isoformat(),
            days_count=3,
            reason="Keperluan keluarga",
            status="pending",
            created_by=hr_user.id,
        )
    )

    db.commit()
    return {
        "jobs": 2,
        "candidates": 5,
        "interviews": 1,
        "invites": 1,
        "letters": 1,
        "policy_docs": 1,
        "onboarding_cases": 1,
        "surveys": 1,
        "feedback_drafts": 1,
        "attendance_reports": 1,
        "employees": 2,
        "leaves": 1,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed demo data for HR Recruitment Copilot.")
    parser.add_argument("--reset", action="store_true", help="Hapus data demo sebelumnya lalu isi ulang.")
    args = parser.parse_args()

    init_db()
    with SessionLocal() as db:
        result = seed_demo_data(db, reset=args.reset)
    if result.get("skipped"):
        print("Data demo sudah ada. Gunakan --reset untuk mengisi ulang.")
    else:
        print("Data demo berhasil dibuat:", result)


if __name__ == "__main__":
    main()

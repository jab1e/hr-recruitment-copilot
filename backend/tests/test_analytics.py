"""Tests for Module 4: Performance, Engagement & People Analytics (/api/analytics)."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import AuditAction, AuditLog
from app.routers.auth import seed_default_users
from tests.conftest import auth_headers


def test_survey_analysis_export_and_rbac(client: TestClient, db_session: Session):
    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_headers = auth_headers(client, "hm@kantor.local", "hm123456")

    csv_content = (
        "divisi,komentar,skor\n"
        "Engineering,Beban kerja terlalu berat dan sering lembur sampai burnout,2\n"
        "Engineering,Gaji kecil dan kurang tunjangan dibanding pasar,2\n"
        "Product,Tim sangat solid dan lingkungan kerja mendukung,5\n"
        "HR,Atasan cukup baik namun komunikasi perlu lebih jelas,3\n"
    ).encode("utf-8")

    # HM forbidden
    hm_res = client.post(
        "/api/analytics/surveys/analyze",
        headers=hm_headers,
        data={"title": "Survei Q4", "survey_type": "engagement"},
        files={"file": ("survey.csv", csv_content, "text/csv")},
    )
    assert hm_res.status_code == 403

    # HR analyzes survey
    res = client.post(
        "/api/analytics/surveys/analyze",
        headers=hr_headers,
        data={"title": "Survei Keterlibatan Q4", "survey_type": "engagement"},
        files={"file": ("survey.csv", csv_content, "text/csv")},
    )
    assert res.status_code == 201, res.text
    report = res.json()
    report_id = report["id"]
    assert report["total_responses"] == 4
    assert report["sentiment_breakdown_json"]["negative"] == 2
    assert report["sentiment_breakdown_json"]["positive"] >= 1
    assert len(report["themes_json"]) >= 2
    assert len(report["division_breakdown_json"]) == 3
    assert len(report["actionable_insights_json"]) >= 2

    # Audit log created
    assert (
        db_session.query(AuditLog)
        .filter(AuditLog.action == AuditAction.SURVEY_ANALYZED, AuditLog.target_id == report_id)
        .first()
        is not None
    )

    # Export XLSX returns valid zip header (PK)
    export_res = client.get(f"/api/analytics/surveys/{report_id}/export/xlsx", headers=hr_headers)
    assert export_res.status_code == 200
    assert export_res.content[:2] == b"PK"

    # HM cannot list or export surveys
    assert client.get("/api/analytics/surveys", headers=hm_headers).status_code == 403
    assert client.get(f"/api/analytics/surveys/{report_id}/export/xlsx", headers=hm_headers).status_code == 403


def test_feedback_bias_detection_and_hm_isolation(client: TestClient, db_session: Session):
    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_headers = auth_headers(client, "hm@kantor.local", "hm123456")

    # HR creates a draft
    hr_res = client.post(
        "/api/analytics/feedback/assist",
        headers=hr_headers,
        json={
            "employee_name": "Budi Santoso",
            "department": "Operations",
            "review_period": "Q4 2026",
            "mode": "feedback_polish",
            "raw_notes": "Orangnya rajin tapi kadang lambat koordinasi dengan tim lain.",
        },
    )
    assert hr_res.status_code == 201, hr_res.text
    hr_draft_id = hr_res.json()["id"]

    # HM creates a draft with biased words
    hm_res = client.post(
        "/api/analytics/feedback/assist",
        headers=hm_headers,
        json={
            "employee_name": "Rina Wijaya",
            "department": "Engineering",
            "review_period": "Q4 2026",
            "mode": "okr_builder",
            "raw_notes": "Dia terkesan malas saat rapat dan terlalu baper saat diberi masukan.",
        },
    )
    assert hm_res.status_code == 201, hm_res.text
    hm_draft = hm_res.json()
    assert "malas" in hm_draft["bias_flags_json"]
    assert "baper" in hm_draft["bias_flags_json"]
    assert len(hm_draft["suggested_okrs_json"]) >= 2
    assert hm_draft["polished_feedback_id"]

    # Audit log created
    assert (
        db_session.query(AuditLog)
        .filter(AuditLog.action == AuditAction.FEEDBACK_ASSISTED, AuditLog.target_id == hm_draft["id"])
        .first()
        is not None
    )

    # HM only sees own drafts
    hm_list = client.get("/api/analytics/feedback", headers=hm_headers)
    assert hm_list.status_code == 200
    hm_ids = {item["id"] for item in hm_list.json()}
    assert hm_draft["id"] in hm_ids
    assert hr_draft_id not in hm_ids

    # HR sees both drafts
    hr_list = client.get("/api/analytics/feedback", headers=hr_headers)
    assert hr_list.status_code == 200
    hr_ids = {item["id"] for item in hr_list.json()}
    assert hm_draft["id"] in hr_ids
    assert hr_draft_id in hr_ids


def test_attendance_anomaly_detection_and_rbac(client: TestClient, db_session: Session):
    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_headers = auth_headers(client, "hm@kantor.local", "hm123456")

    csv_content = (
        "nama,divisi,tanggal,telat_menit,lembur_jam,status\n"
        # Andi: burnout overtime >= 30h (high risk)
        "Andi,Engineering,2026-11-01,0,12,hadir\n"
        "Andi,Engineering,2026-11-02,0,10,hadir\n"
        "Andi,Engineering,2026-11-03,0,10,hadir\n"
        # Sari: repeated lateness >= 3 (> 15 min) -> medium
        "Sari,Marketing,2026-11-01,20,0,hadir\n"
        "Sari,Marketing,2026-11-02,25,0,hadir\n"
        "Sari,Marketing,2026-11-03,30,0,hadir\n"
        # Dedi: high absences >= 3 -> medium
        "Dedi,Sales,2026-11-01,0,0,absen\n"
        "Dedi,Sales,2026-11-02,0,0,alpha\n"
        "Dedi,Sales,2026-11-03,0,0,mangkir\n"
        # Normal employee
        "Tono,Finance,2026-11-01,5,2,hadir\n"
    ).encode("utf-8")

    # HM forbidden
    hm_res = client.post(
        "/api/analytics/attendance/analyze",
        headers=hm_headers,
        data={"title": "Absensi Nov", "period_label": "November 2026"},
        files={"file": ("attendance.csv", csv_content, "text/csv")},
    )
    assert hm_res.status_code == 403

    # HR analyzes attendance
    res = client.post(
        "/api/analytics/attendance/analyze",
        headers=hr_headers,
        data={"title": "Absensi November", "period_label": "November 2026"},
        files={"file": ("attendance.csv", csv_content, "text/csv")},
    )
    assert res.status_code == 201, res.text
    report = res.json()
    assert report["total_employees"] == 4
    assert report["total_records"] == 10
    assert report["anomalies_count"] == 3
    assert report["high_risk_count"] == 1

    # Sorted high -> medium -> name
    anomalies = report["anomalies_json"]
    assert anomalies[0]["employee_name"] == "Andi"
    assert anomalies[0]["risk_level"] == "high"
    assert anomalies[0]["total_overtime_hours"] == 32.0

    by_name = {a["employee_name"]: a for a in anomalies}
    assert by_name["Sari"]["late_count"] == 3
    assert by_name["Dedi"]["absence_days"] == 3

    # Audit log created
    assert (
        db_session.query(AuditLog)
        .filter(AuditLog.action == AuditAction.ATTENDANCE_ANALYZED, AuditLog.target_id == report["id"])
        .first()
        is not None
    )

    # HM cannot list attendance reports
    assert client.get("/api/analytics/attendance", headers=hm_headers).status_code == 403


def test_dashboard_overview_hr_and_hm_scoping(client: TestClient, db_session: Session):
    from app.models import Candidate, CandidateStage, HRLetter, Job, JobStatus, OnboardingCase, User

    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_headers = auth_headers(client, "hm@kantor.local", "hm123456")

    hr_user = db_session.query(User).filter(User.email == "hr@kantor.local").first()
    hm_user = db_session.query(User).filter(User.email == "hm@kantor.local").first()

    job_hm = Job(
        title="Backend Engineer",
        department="Engineering",
        status=JobStatus.OPEN,
        created_by=hr_user.id,
        assigned_hm_id=hm_user.id,
    )
    job_other = Job(
        title="Finance Manager",
        department="Finance",
        status=JobStatus.OPEN,
        created_by=hr_user.id,
        assigned_hm_id=None,
    )
    db_session.add_all([job_hm, job_other])
    db_session.flush()

    db_session.add_all([
        Candidate(job_id=job_hm.id, anon_code="K-HM1", stage=CandidateStage.SHORTLISTED),
        Candidate(job_id=job_hm.id, anon_code="K-HM2", stage=CandidateStage.INTERVIEW),
        Candidate(job_id=job_other.id, anon_code="K-OT1", stage=CandidateStage.NEW),
        HRLetter(
            letter_type="offering",
            letter_number="001/HR/2026",
            recipient_name="Andi",
            position_title="Backend Engineer",
            rendered_markdown="Isi surat",
            created_by=hr_user.id,
        ),
        OnboardingCase(
            employee_name="Andi",
            position_title="Backend Engineer",
            portal_token="tok-overview-1",
            status="pending_docs",
            created_by=hr_user.id,
        ),
    ])
    db_session.commit()

    # HR sees everything
    hr_res = client.get("/api/analytics/overview", headers=hr_headers)
    assert hr_res.status_code == 200, hr_res.text
    hr_data = hr_res.json()
    assert hr_data["total_jobs"] >= 2
    assert hr_data["open_jobs"] >= 2
    assert hr_data["total_candidates"] >= 3
    assert hr_data["pipeline_funnel"]["shortlisted"] >= 1
    assert hr_data["pipeline_funnel"]["interview"] >= 1
    assert hr_data["total_letters"] >= 1
    assert hr_data["onboarding_active"] >= 1

    # HM only sees assigned job and org-wide HR counters are zeroed
    hm_res = client.get("/api/analytics/overview", headers=hm_headers)
    assert hm_res.status_code == 200, hm_res.text
    hm_data = hm_res.json()
    assert hm_data["total_jobs"] == 1
    assert hm_data["total_candidates"] == 2
    assert hm_data["pipeline_funnel"]["shortlisted"] == 1
    assert hm_data["pipeline_funnel"]["interview"] == 1
    assert hm_data["total_letters"] == 0
    assert hm_data["onboarding_active"] == 0
    assert hm_data["onboarding_completed"] == 0
    assert hm_data["high_risk_attendance_anomalies"] == 0


def test_dashboard_overview_filters_and_exports(client: TestClient, db_session: Session):
    from app.models import Candidate, CandidateStage, Job, JobStatus, User

    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_headers = auth_headers(client, "hm@kantor.local", "hm123456")

    hr_user = db_session.query(User).filter(User.email == "hr@kantor.local").first()
    hm_user = db_session.query(User).filter(User.email == "hm@kantor.local").first()

    job_eng = Job(
        title="Platform Engineer",
        department="Engineering",
        status=JobStatus.OPEN,
        created_by=hr_user.id,
        assigned_hm_id=hm_user.id,
    )
    job_mkt = Job(
        title="Brand Specialist",
        department="Marketing",
        status=JobStatus.OPEN,
        created_by=hr_user.id,
    )
    db_session.add_all([job_eng, job_mkt])
    db_session.flush()

    db_session.add_all([
        Candidate(job_id=job_eng.id, anon_code="K-E1", stage=CandidateStage.SHORTLISTED),
        Candidate(job_id=job_mkt.id, anon_code="K-M1", stage=CandidateStage.NEW),
    ])
    db_session.commit()

    # Department filter
    eng_res = client.get("/api/analytics/overview?department=Engineering", headers=hr_headers)
    assert eng_res.status_code == 200, eng_res.text
    eng_data = eng_res.json()
    assert eng_data["total_jobs"] == 1
    assert eng_data["total_candidates"] == 1
    assert "Engineering" in eng_data["departments"]
    assert eng_data["applied_filters"]["department"] == "Engineering"

    # Future date filter returns 0 candidates
    fut_res = client.get(
        "/api/analytics/overview?date_from=2099-01-01&date_to=2099-12-31",
        headers=hr_headers,
    )
    assert fut_res.status_code == 200
    assert fut_res.json()["total_candidates"] == 0

    # XLSX & PDF export for HR and HM
    xlsx_res = client.get(
        "/api/analytics/overview/export/xlsx?department=Engineering",
        headers=hr_headers,
    )
    assert xlsx_res.status_code == 200
    assert xlsx_res.content[:2] == b"PK"

    pdf_res = client.get(
        "/api/analytics/overview/export/pdf?department=Engineering",
        headers=hm_headers,
    )
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"

"""Tests for Phase 1: Company Profile, logo upload, and official PDF letterhead."""

from __future__ import annotations

import base64

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.routers.auth import seed_default_users
from tests.conftest import auth_headers

# Minimal valid 1x1 PNG
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def test_company_profile_roundtrip_logo_and_pdf_letterhead(client: TestClient, db_session: Session):
    seed_default_users(db_session)
    hr_headers = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_headers = auth_headers(client, "hm@kantor.local", "hm123456")

    # HM can read profile but cannot edit or upload logo
    assert client.get("/api/settings/company-profile", headers=hm_headers).status_code == 200
    assert (
        client.put(
            "/api/settings/company-profile",
            headers=hm_headers,
            json={"company_name": "Unauthorized PT"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/settings/company-profile/logo",
            headers=hm_headers,
            files={"file": ("logo.png", TINY_PNG, "image/png")},
        ).status_code
        == 403
    )

    # HR updates company profile
    put_res = client.put(
        "/api/settings/company-profile",
        headers=hr_headers,
        json={
            "company_name": "PT Maju Bersama Tbk",
            "company_address": "Jl. Sudirman No. 1, Jakarta",
            "company_phone": "021-555-1234",
            "company_email": "hrd@majubersama.co.id",
            "company_website": "https://majubersama.co.id",
            "hr_signer_name": "Dewi Lestari",
            "hr_signer_title": "VP People Operations",
        },
    )
    assert put_res.status_code == 200, put_res.text
    assert put_res.json()["company_name"] == "PT Maju Bersama Tbk"

    # Reject invalid logo extension
    bad_res = client.post(
        "/api/settings/company-profile/logo",
        headers=hr_headers,
        files={"file": ("logo.txt", b"not an image", "text/plain")},
    )
    assert bad_res.status_code == 400

    # Upload valid PNG logo & fetch it
    logo_res = client.post(
        "/api/settings/company-profile/logo",
        headers=hr_headers,
        files={"file": ("logo.png", TINY_PNG, "image/png")},
    )
    assert logo_res.status_code == 200, logo_res.text
    assert logo_res.json()["has_logo"] is True

    get_logo = client.get("/api/settings/company-profile/logo", headers=hm_headers)
    assert get_logo.status_code == 200
    assert get_logo.headers["content-type"].startswith("image/png")

    # Create HR Letter & export PDF with official letterhead
    letter_res = client.post(
        "/api/letters",
        headers=hr_headers,
        json={
            "letter_type": "offering_letter",
            "recipient_name": "Raka Pratama",
            "position_title": "Senior Engineer",
            "department": "Engineering",
            "start_date": "2027-01-10",
            "salary_idr": 20000000,
        },
    )
    assert letter_res.status_code == 201, letter_res.text
    letter_id = letter_res.json()["id"]
    assert "PT Maju Bersama Tbk" in letter_res.json()["rendered_markdown"]

    pdf_res = client.get(f"/api/letters/{letter_id}/pdf", headers=hr_headers)
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"

    # Executive Overview PDF also renders with letterhead
    exec_pdf = client.get("/api/analytics/overview/export/pdf", headers=hr_headers)
    assert exec_pdf.status_code == 200
    assert exec_pdf.content[:4] == b"%PDF"

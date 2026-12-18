"""Tests for authentication and HR vs Hiring Manager RBAC boundaries."""

from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def test_seed_login_and_rbac_boundaries(client: TestClient) -> None:
    hr_h = auth_headers(client, "hr@kantor.local", "hradmin123")
    hm_h = auth_headers(client, "hm@kantor.local", "hm123456")

    # HM cannot access settings or user management
    assert client.get("/api/settings/ai", headers=hm_h).status_code == 403
    assert client.get("/api/auth/users", headers=hm_h).status_code == 403

    # HR creates a job NOT assigned to HM
    job_resp = client.post(
        "/api/jobs",
        json={"title": "Unassigned Role", "department": "Ops", "level": "Junior"},
        headers=hr_h,
    )
    assert job_resp.status_code == 201
    unassigned_id = job_resp.json()["id"]

    # HM cannot see unassigned job
    assert client.get(f"/api/jobs/{unassigned_id}", headers=hm_h).status_code == 403
    assert all(j["id"] != unassigned_id for j in client.get("/api/jobs", headers=hm_h).json())

    # HR assigns HM to job -> HM can view & approve rubric, but cannot upload or lock
    hm_id = client.get("/api/auth/me", headers=hm_h).json()["id"]
    client.patch(f"/api/jobs/{unassigned_id}", json={"assigned_hm_id": hm_id}, headers=hr_h)
    assert client.get(f"/api/jobs/{unassigned_id}", headers=hm_h).status_code == 200

    gen = client.post(f"/api/jobs/{unassigned_id}/rubric/generate", json={}, headers=hr_h)
    assert gen.status_code == 200
    assert client.post(f"/api/jobs/{unassigned_id}/rubric/approve", headers=hm_h).status_code == 200
    assert client.post(f"/api/jobs/{unassigned_id}/rubric/lock", headers=hm_h).status_code == 403
    assert client.post(f"/api/jobs/{unassigned_id}/rubric/lock", headers=hr_h).status_code == 200

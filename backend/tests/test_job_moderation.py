import uuid
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings

# Reuse the TestClient used throughout the test suite
client = TestClient(app)

# Import helper functions from existing test module
from backend.tests.test_recruiter_assessment import create_recruiter_and_login, create_candidate_and_login


def admin_headers():
    """Login as the pre‑configured admin and return auth headers."""
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def create_job(payload, headers):
    """Create a job via recruiter endpoint and return the JSON response."""
    resp = client.post("/api/v1/recruiter/jobs", json=payload, headers=headers)
    assert resp.status_code == 201
    return resp.json()


def public_jobs():
    """Return the list of public jobs (only PUBLISHED)."""
    resp = client.get("/api/v1/jobs")
    assert resp.status_code == 200
    return resp.json()["items"]


def test_job_creation_and_public_visibility(isolated_db):
    # 1. Register recruiter and obtain token
    rec_headers, _ = create_recruiter_and_login()

    # 2. Create a job – payload follows JobCreate schema
    uid = uuid.uuid4().hex[:6]
    job_payload = {
        "title": f"Backend Engineer {uid}",
        "description": "Develop robust backend services using FastAPI and SQLAlchemy.",
        "location": "Remote",
        "employment_type": "Full-time",
        "experience_level": "Mid-Level",
        "min_salary": 80000,
        "max_salary": 120000,
        "salary_currency": "USD",
        "responsibilities": "Design APIs, write tests",
        "qualifications": "3+ years experience",
        "application_deadline": None,
        "required_skills": ["Python", "FastAPI", "SQLAlchemy"]
    }
    job = create_job(job_payload, rec_headers)
    job_id = job["id"]

    # 3. Verify initial status is MODERATION_PENDING
    assert job["status"] == "MODERATION_PENDING"

    # 4. Verify pending job is not visible in public listings
    public = public_jobs()
    assert all(item["id"] != job_id for item in public)

    # 5. Admin approves the job
    admin_hdr = admin_headers()
    approve_resp = client.post(f"/api/v1/admin/jobs/{job_id}/approve", headers=admin_hdr)
    assert approve_resp.status_code == 200
    approve_data = approve_resp.json()
    assert approve_data["new_status"] == "PUBLISHED"

    # 6. Verify job now appears in public listings
    public = public_jobs()
    assert any(item["id"] == job_id and item["status"] == "PUBLISHED" for item in public)

    # 7. Create a second job that will be rejected
    uid2 = uuid.uuid4().hex[:6]
    job2_payload = job_payload.copy()
    job2_payload["title"] = f"Backend Engineer REJECT {uid2}"
    job2 = create_job(job2_payload, rec_headers)
    job2_id = job2["id"]
    assert job2["status"] == "MODERATION_PENDING"

    # 8. Admin rejects the second job with a valid reason
    reject_resp = client.post(
        f"/api/v1/admin/jobs/{job2_id}/reject",
        json={"notes": "Insufficient details in description"},
        headers=admin_hdr,
    )
    assert reject_resp.status_code == 200
    reject_data = reject_resp.json()
    assert reject_data["new_status"] == "MODERATION_REJECTED"

    # 9. Verify rejected job remains hidden from public listings
    public = public_jobs()
    assert all(item["id"] != job2_id for item in public)

    # 10. Ensure recruiter cannot approve/reject (403 Forbidden)
    forbid_approve = client.post(f"/api/v1/admin/jobs/{job_id}/approve", headers=rec_headers)
    assert forbid_approve.status_code == 403
    forbid_reject = client.post(
        f"/api/v1/admin/jobs/{job2_id}/reject",
        json={"notes": "test"},
        headers=rec_headers,
    )
    assert forbid_reject.status_code == 403

    # 11. Ensure candidate cannot approve/reject (403 Forbidden)
    cand_headers, _ = create_candidate_and_login()
    cand_approve = client.post(f"/api/v1/admin/jobs/{job_id}/approve", headers=cand_headers)
    assert cand_approve.status_code == 403
    cand_reject = client.post(
        f"/api/v1/admin/jobs/{job2_id}/reject",
        json={"notes": "test"},
        headers=cand_headers,
    )
    assert cand_reject.status_code == 403

    # 12. Missing or invalid rejection notes should be rejected (422)
    missing_notes = client.post(
        f"/api/v1/admin/jobs/{job2_id}/reject",
        json={},
        headers=admin_hdr,
    )
    assert missing_notes.status_code == 422
    short_notes = client.post(
        f"/api/v1/admin/jobs/{job2_id}/reject",
        json={"notes": "bad"},
        headers=admin_hdr,
    )
    assert short_notes.status_code == 422

    # 13. Existing generic moderation endpoint still works – approve a fresh pending job
    uid3 = uuid.uuid4().hex[:6]
    job3_payload = job_payload.copy()
    job3_payload["title"] = f"Backend Engineer MOD {uid3}"
    job3 = create_job(job3_payload, rec_headers)
    job3_id = job3["id"]
    # Use PUT moderation endpoint to set PUBLISHED
    mod_resp = client.put(
        f"/api/v1/admin/jobs/{job3_id}/moderate",
        json={"new_status": "PUBLISHED"},
        headers=admin_hdr,
    )
    assert mod_resp.status_code == 200
    mod_data = mod_resp.json()
    assert mod_data["new_status"] == "PUBLISHED"
    # Verify visibility
    public = public_jobs()
    assert any(item["id"] == job3_id for item in public)

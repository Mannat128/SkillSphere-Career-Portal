
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.core.config import settings
from app.models.user import User
from app.models.candidate import Candidate, JobAlertPreference
from app.models.notification import Notification
from app.models.job import Job, JobStatusEnum
from app.services.job_alert_service import JobAlertService


client = TestClient(app)


def get_admin_headers():
    """Authenticate the configured admin and return request headers."""

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.ADMIN_EMAIL,
            "password": settings.ADMIN_PASSWORD,
        },
    )

    assert login.status_code == 200, (
        f"Admin login failed: {login.text}"
    )

    token = login.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}


def create_test_candidate(
    db: Session,
    email_prefix="alert_cand",
):
    """Register a candidate and retrieve the database records."""

    unique = uuid.uuid4().hex[:6]
    email = f"{email_prefix}_{unique}@example.com"

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"Candidate {unique}",
            "email": email,
            "password": "Password123!",
        },
    )

    assert reg.status_code == 201, (
        f"Candidate registration failed: {reg.text}"
    )

    user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    assert user is not None

    user.is_verified = True
    db.commit()
    db.refresh(user)

    candidate = (
        db.query(Candidate)
        .filter(Candidate.user_id == user.id)
        .first()
    )

    assert candidate is not None

    return user, candidate


def test_job_alert_matching_criteria(isolated_db):
    """Verify job matching against candidate alert preferences."""

    db: Session = isolated_db()

    try:
        user, candidate = create_test_candidate(
            db,
            "match_crit",
        )

        preference = JobAlertPreference(
            candidate_id=candidate.id,
            keywords="FastAPI Python",
            preferred_location="Remote",
            preferred_job_type="Full-time",
            experience_level="Mid-Level",
            is_active=True,
        )

        db.add(preference)
        db.commit()

        # Job 1: Matches all configured criteria.
        matching_job = Job(
            recruiter_id=1,
            company_id=1,
            title="Senior FastAPI Backend Engineer",
            description=(
                "Developing scalable web APIs using "
                "Python and modern architectures."
            ),
            location="Remote",
            employment_type="Full-time",
            experience_level="Mid-Level",
            status=JobStatusEnum.PUBLISHED,
        )

        # Job 2: Location does not match.
        location_mismatch_job = Job(
            recruiter_id=1,
            company_id=1,
            title="FastAPI Engineer",
            description="Python developer.",
            location="New York, NY",
            employment_type="Full-time",
            experience_level="Mid-Level",
            status=JobStatusEnum.PUBLISHED,
        )

        # Inactive preference should never match.
        inactive_preference = JobAlertPreference(
            candidate_id=candidate.id,
            keywords="FastAPI",
            is_active=False,
        )

        assert (
            JobAlertService.match_job_against_preference(
                matching_job,
                preference,
            )
            is True
        )

        assert (
            JobAlertService.match_job_against_preference(
                location_mismatch_job,
                preference,
            )
            is False
        )

        assert (
            JobAlertService.match_job_against_preference(
                matching_job,
                inactive_preference,
            )
            is False
        )

    finally:
        db.close()


def test_job_alert_dispatch_and_duplicate_prevention(isolated_db):
    """Verify notification dispatch and duplicate prevention."""

    db: Session = isolated_db()

    try:
        admin_headers = get_admin_headers()

        user, candidate = create_test_candidate(
            db,
            "dispatch_test",
        )

        # Configure candidate job alert preference.
        preference = JobAlertPreference(
            candidate_id=candidate.id,
            keywords="DevOps Cloud",
            preferred_location="Remote",
            is_active=True,
        )

        db.add(preference)
        db.commit()

        # Create a published job.
        job = Job(
            recruiter_id=1,
            company_id=1,
            title=f"Cloud DevOps Architect {uuid.uuid4().hex[:6]}",
            description="Kubernetes, AWS Cloud and CI/CD pipelines.",
            location="Remote",
            employment_type="Full-time",
            experience_level="Senior",
            status=JobStatusEnum.PUBLISHED,
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        # First dispatch should create a notification.
        result_first = JobAlertService.dispatch_job_alerts(
            db,
            job,
        )

        assert result_first["dispatched"] >= 1
        assert result_first["in_app_sent"] >= 1

        notification = (
            db.query(Notification)
            .filter(
                Notification.user_id == user.id,
                Notification.type == "JOB_ALERT",
                Notification.message.like(f"%{job.title}%"),
            )
            .first()
        )

        assert notification is not None
        assert job.title in notification.message

        # Second dispatch should prevent duplicate notifications.
        result_second = JobAlertService.dispatch_job_alerts(
            db,
            job,
        )

        assert result_second["in_app_sent"] == 0

    finally:
        db.close()


def test_job_approval_triggers_alerts(isolated_db):
    """Verify admin approval automatically dispatches job alerts."""

    db: Session = isolated_db()

    try:
        admin_headers = get_admin_headers()

        user, candidate = create_test_candidate(
            db,
            "admin_approve",
        )

        alert_technology = (
            f"Kubernetes_{uuid.uuid4().hex[:4]}"
        )

        preference = JobAlertPreference(
            candidate_id=candidate.id,
            keywords=alert_technology,
            is_active=True,
        )

        db.add(preference)
        db.commit()

        # Create a job awaiting moderation.
        job = Job(
            recruiter_id=1,
            company_id=1,
            title=f"Site Reliability Engineer with {alert_technology}",
            description=(
                f"Managing {alert_technology} clusters "
                "and infrastructure."
            ),
            location="Remote",
            status=JobStatusEnum.MODERATION_PENDING,
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        # Admin approves the job.
        approval_response = client.post(
            f"/api/v1/admin/jobs/{job.id}/approve",
            headers=admin_headers,
        )

        assert approval_response.status_code == 200, (
            f"Job approval failed: {approval_response.text}"
        )

        approval_data = approval_response.json()

        assert approval_data["new_status"] == "PUBLISHED"
        assert approval_data.get("job_alerts_dispatched", 0) >= 1

        # Verify notification through a separate SQLite session.
        db2: Session = isolated_db()

        try:
            notification = (
                db2.query(Notification)
                .filter(
                    Notification.user_id == user.id,
                    Notification.type == "JOB_ALERT",
                )
                .first()
            )

            assert notification is not None

            assert (
                alert_technology in notification.message
                or job.title in notification.message
            )

        finally:
            db2.close()

    finally:
        db.close()

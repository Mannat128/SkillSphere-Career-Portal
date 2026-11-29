
import uuid
import datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.core.config import settings

from app.models.user import User
from app.models.candidate import Candidate
from app.models.job import Job, JobStatusEnum
from app.models.proctoring import ProctoringSession

from app.services import proctoring_cleanup
from app.services import storage_service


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


def create_candidate_user(
    db: Session,
    prefix="phase3",
):
    """Register a candidate and retrieve the corresponding database records."""

    unique = uuid.uuid4().hex[:6]
    email = f"{prefix}_{unique}@example.com"
    password = "Password123!"

    registration = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"User {unique}",
            "email": email,
            "password": password,
        },
    )

    assert registration.status_code == 201, (
        f"Candidate registration failed: {registration.text}"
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

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )

    assert login.status_code == 200, (
        f"Candidate login failed: {login.text}"
    )

    token = login.json()["access_token"]

    return (
        user,
        candidate,
        {"Authorization": f"Bearer {token}"},
    )


def test_technical_assessment_flow_and_seeding(isolated_db):
    """Verify candidate assessment seeding and end-to-end quiz flow."""

    db: Session = isolated_db()

    try:
        user, candidate, headers = create_candidate_user(
            db,
            "quiz_user",
        )

        # 1. Verify seeded assessments exist.
        list_response = client.get(
            "/api/v1/assessments",
            headers=headers,
        )

        assert list_response.status_code == 200

        assessments = list_response.json()

        assert len(assessments) >= 1

        assessment_id = assessments[0]["id"]

        # 2. Start assessment attempt.
        start_response = client.post(
            f"/api/v1/assessments/{assessment_id}/start",
            headers=headers,
        )

        assert start_response.status_code == 200

        attempt_data = start_response.json()

        attempt_id = attempt_data["attempt_id"]

        assert len(attempt_data["questions"]) > 0

        # Verify correct options are hidden from the question payload.
        for question in attempt_data["questions"]:
            assert "correct_option" not in question

        # 3. Submit assessment attempt.
        first_question = attempt_data["questions"][0]

        submit_response = client.post(
            f"/api/v1/assessments/attempts/{attempt_id}/submit",
            headers=headers,
            json={
                "answers": [
                    {
                        "question_id": first_question["id"],
                        "selected_option": "B",
                    }
                ]
            },
        )

        assert submit_response.status_code == 200

        submit_data = submit_response.json()

        assert "score" in submit_data
        assert "passed" in submit_data

        # 4. View assessment history.
        history_response = client.get(
            "/api/v1/assessments/attempts/history",
            headers=headers,
        )

        assert history_response.status_code == 200

        history = history_response.json()

        assert len(history) >= 1
        assert history[0]["assessment_id"] == assessment_id

    finally:
        db.close()


def test_support_ticket_lifecycle(isolated_db):
    """Verify candidate ticket creation, reply, attachment and admin management."""

    db: Session = isolated_db()

    try:
        admin_headers = get_admin_headers()

        user, candidate, candidate_headers = create_candidate_user(
            db,
            "ticket_user",
        )

        # 1. Candidate creates a ticket with an attachment.
        create_response = client.post(
            "/api/v1/support-tickets",
            headers=candidate_headers,
            data={
                "subject": "Need help with Proctoring setup",
                "description": (
                    "My webcam is having trouble streaming the video."
                ),
                "category": "ASSESSMENT",
                "priority": "HIGH",
            },
            files=[
                (
                    "files",
                    (
                        "issue.png",
                        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR",
                        "image/png",
                    ),
                )
            ],
        )

        assert create_response.status_code == 200, (
            f"Ticket creation failed: {create_response.text}"
        )

        ticket_data = create_response.json()["ticket"]

        ticket_id = ticket_data["id"]

        assert ticket_data["status"] == "OPEN"
        assert ticket_data["priority"] == "HIGH"
        assert len(ticket_data["attachments"]) == 1

        # 2. Candidate posts a message.
        message_response = client.post(
            f"/api/v1/support-tickets/{ticket_id}/messages",
            headers=candidate_headers,
            data={
                "message": "Any update on this issue?",
            },
        )

        assert message_response.status_code == 200

        # 3. Admin views the ticket.
        admin_view = client.get(
            f"/api/v1/support-tickets/{ticket_id}",
            headers=admin_headers,
        )

        assert admin_view.status_code == 200
        assert len(admin_view.json()["messages"]) >= 1

        # 4. Admin updates ticket status to RESOLVED.
        status_response = client.patch(
            (
                f"/api/v1/support-tickets/admin/{ticket_id}"
                "/status?new_status=RESOLVED"
            ),
            headers=admin_headers,
        )

        assert status_response.status_code == 200
        assert status_response.json()["status"] == "RESOLVED"

    finally:
        db.close()


def test_proctoring_retention_and_cleanup(
    isolated_db,
    monkeypatch,
    tmp_path,
):
    """Verify expired recordings are cleaned up safely."""

    db: Session = isolated_db()

    try:
        user, candidate, headers = create_candidate_user(
            db,
            "proc_clean",
        )

        # Use temporary storage instead of the real project directory.
        test_recording_dir = tmp_path / "private_recordings"
        test_recording_dir.mkdir(parents=True, exist_ok=True)

        # Patch the directory actually used by StorageService.
        monkeypatch.setattr(
            storage_service,
            "PRIVATE_RECORDING_DIR",
            test_recording_dir.resolve(),
        )

        # Keep the cleanup module's directory consistent as well.
        monkeypatch.setattr(
            proctoring_cleanup,
            "PRIVATE_RECORDING_DIR",
            test_recording_dir.resolve(),
        )

        # Import prerequisite models.
        from app.models.recruiter_assessment import (
            JobAssessment,
            AssessmentAssignment,
            CandidateAssessmentAttempt,
        )

        from app.models.application import Application

        # 1. Create prerequisite Job.
        job = Job(
            recruiter_id=1,
            company_id=1,
            title=f"Test Eng {uuid.uuid4().hex[:4]}",
            description="Testing proctoring retention.",
            location="Remote",
            status=JobStatusEnum.PUBLISHED,
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        # 2. Create JobAssessment.
        job_assessment = JobAssessment(
            job_id=job.id,
            is_enabled=True,
            title="Retention Test Assessment",
        )

        db.add(job_assessment)
        db.commit()
        db.refresh(job_assessment)

        # 3. Create Application.
        application_record = Application(
            job_id=job.id,
            candidate_id=candidate.id,
            current_status="SHORTLISTED",
        )

        db.add(application_record)
        db.commit()
        db.refresh(application_record)

        # 4. Create AssessmentAssignment.
        assignment = AssessmentAssignment(
            application_id=application_record.id,
            job_id=job.id,
            candidate_id=candidate.id,
            job_assessment_id=job_assessment.id,
            status="PENDING",
            config_snapshot={},
            assigned_questions=[],
            private_answer_key={},
        )

        db.add(assignment)
        db.commit()
        db.refresh(assignment)

        # 5. Create a genuinely submitted and expired assessment attempt.
        now = datetime.datetime.utcnow()
        retention_days = max(
            1,
            int(settings.RECORDING_RETENTION_DAYS),
        )

        submitted_at = now - datetime.timedelta(
            days=retention_days + 1
        )

        assessment_attempt = CandidateAssessmentAttempt(
            assignment_id=assignment.id,
            candidate_id=candidate.id,
            started_at=submitted_at - datetime.timedelta(minutes=30),
            expires_at=submitted_at + datetime.timedelta(minutes=20),
            submitted_at=submitted_at,
            is_submitted=True,
            saved_answers={},
            marked_for_review=[],
        )

        db.add(assessment_attempt)
        db.commit()
        db.refresh(assessment_attempt)

        # 6. Create an expired recording file in temporary storage.
        recording_filename = (
            f"test_expired_{uuid.uuid4().hex[:6]}.webm"
        )

        test_file = test_recording_dir / recording_filename

        test_file.write_bytes(
            b"\x1a\x45\xdf\xa3dummydata"
        )

        proctoring_session = ProctoringSession(
            assignment_id=assignment.id,
            candidate_id=candidate.id,
            consent_given=True,
            camera_permission_granted=True,
            session_status="COMPLETED",
            recording_filename=test_file.name,
            recording_path=str(test_file.resolve()),
            recording_completed_at=(
                now - datetime.timedelta(days=31)
            ),
            delete_after=(
                now - datetime.timedelta(days=1)
            ),
        )

        db.add(proctoring_session)
        db.commit()
        db.refresh(proctoring_session)

        assert test_file.exists() is True
        assert assessment_attempt.is_submitted is True

        # 7. Run recording cleanup.
        deleted = proctoring_cleanup.cleanup_expired_recordings(db)

        assert deleted >= 1

        # 8. Verify file deletion and database metadata.
        assert test_file.exists() is False

        db.refresh(proctoring_session)

        assert proctoring_session.recording_deleted_at is not None
        assert proctoring_session.recording_path is None
        assert proctoring_session.session_status == "DELETED"

        # The assessment attempt and audit/session record are retained.
        assert db.query(CandidateAssessmentAttempt).filter(
            CandidateAssessmentAttempt.id == assessment_attempt.id
        ).first() is not None

        assert db.query(ProctoringSession).filter(
            ProctoringSession.id == proctoring_session.id
        ).first() is not None

    finally:
        db.close()

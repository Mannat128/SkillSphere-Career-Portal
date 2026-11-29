
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.user import User, UserRole
from app.models.candidate import Candidate, CandidateSkill
from app.models.skill import Skill
from app.core.security import create_access_token
from app.services import storage_service
from app.services.storage_service import StorageService


@pytest.fixture
def client():
    return TestClient(app)


def test_personalized_job_recommendations_endpoint(client, isolated_db):
    """Verify GET /jobs/recommended calculates skill-based match scores."""

    db = isolated_db()

    try:
        # 1. Create candidate user
        candidate_user = (
            db.query(User)
            .filter(User.email == "recs_tester@example.com")
            .first()
        )

        if not candidate_user:
            candidate_user = User(
                email="recs_tester@example.com",
                hashed_password="hashed_pwd",
                full_name="Recs Tester",
                role=UserRole.CANDIDATE,
                is_active=True,
                is_verified=True,
            )
            db.add(candidate_user)
            db.commit()
            db.refresh(candidate_user)

        # 2. Create candidate profile
        cand = (
            db.query(Candidate)
            .filter(Candidate.user_id == candidate_user.id)
            .first()
        )

        if not cand:
            cand = Candidate(user_id=candidate_user.id)
            db.add(cand)
            db.commit()
            db.refresh(cand)

        # 3. Add React skill
        react_skill = (
            db.query(Skill)
            .filter(Skill.name == "React")
            .first()
        )

        if not react_skill:
            react_skill = Skill(name="React", category="Frontend")
            db.add(react_skill)
            db.commit()
            db.refresh(react_skill)

        cand_skill = (
            db.query(CandidateSkill)
            .filter(
                CandidateSkill.candidate_id == cand.id,
                CandidateSkill.skill_id == react_skill.id,
            )
            .first()
        )

        if not cand_skill:
            cand_skill = CandidateSkill(
                candidate_id=cand.id,
                skill_id=react_skill.id,
                proficiency="Advanced",
                years_of_experience=3.0,
            )
            db.add(cand_skill)
            db.commit()

        token = create_access_token(
            candidate_user.email,
            candidate_user.role.value,
            candidate_user.id,
        )

    finally:
        db.close()

    # 4. Call recommendation endpoint
    response = client.get(
        "/api/v1/jobs/recommended?limit=5",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text

    data = response.json()

    assert "items" in data
    assert "candidate_skills_count" in data
    assert data["candidate_skills_count"] >= 1

    for item in data["items"]:
        assert "match_score" in item
        assert 0 <= item["match_score"] <= 100
        assert "matched_skills" in item
        assert "missing_skills" in item


def test_storage_service_local_save_retrieve_and_delete(
    tmp_path, monkeypatch
):
    """Test local storage save, access verification, and cleanup."""

    from app.core.config import settings

    monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")

    # Keep all test recordings inside pytest's temporary directory.
    monkeypatch.setattr(
        storage_service,
        "PRIVATE_RECORDING_DIR",
        tmp_path,
    )

    test_file = tmp_path / "sample_video.webm"
    test_content = bytes.fromhex("1A45DFA30102030405060708")
    test_file.write_bytes(test_content)

    stored_ref = StorageService.save_recording_file(
        source_path=test_file,
        destination_filename="test_storage_rec.webm",
        content_type="video/webm",
    )

    assert os.path.exists(stored_ref)
    assert StorageService.is_file_available(stored_ref) is True

    deleted = StorageService.delete_recording(stored_ref)

    assert deleted is True
    assert StorageService.is_file_available(stored_ref) is False
    assert not os.path.exists(stored_ref)


def test_storage_service_s3_configuration_validation(monkeypatch):
    """Test S3 storage configuration validation."""

    from app.core.config import settings

    monkeypatch.setattr(settings, "STORAGE_BACKEND", "s3")
    monkeypatch.setattr(settings, "AWS_S3_BUCKET_NAME", None)

    with pytest.raises(Exception) as excinfo:
        StorageService._get_s3_client()

    assert (
        "AWS_S3_BUCKET_NAME" in str(excinfo.value)
        or "boto3" in str(excinfo.value)
    )

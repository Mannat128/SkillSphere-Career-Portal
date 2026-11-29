
import uuid

from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings


client = TestClient(app)


def register_candidate_and_get_headers():
    """Register a candidate and return authenticated headers."""

    test_email = f"assessment_test_{uuid.uuid4().hex[:10]}@example.com"
    password = "Password123!"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Assessment Test Candidate",
            "email": test_email,
            "password": password,
        },
    )

    assert register_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": test_email,
            "password": password,
        },
    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}


def test_health_check():
    """Verify application health endpoint."""

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_admin_login(isolated_db):
    """Verify Admin account can authenticate with configured credentials."""

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.ADMIN_EMAIL,
            "password": settings.ADMIN_PASSWORD,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert "access_token" in data
    assert data["user"]["role"] == "ADMIN"
    assert data["user"]["email"] == settings.ADMIN_EMAIL


def test_login_invalid_credentials(isolated_db):
    """Verify that wrong password returns 401 Unauthorized."""

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.ADMIN_EMAIL,
            "password": "completely_wrong_password",
        },
    )

    assert response.status_code == 401


def test_candidate_registration_and_flow(isolated_db):
    """Test candidate registration, login and profile access."""

    test_email = f"candidate_test_{uuid.uuid4().hex[:10]}@example.com"
    password = "Password123!"

    reg_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Candidate",
            "email": test_email,
            "password": password,
        },
    )

    assert reg_response.status_code == 201

    reg_data = reg_response.json()

    assert reg_data["email"] == test_email
    assert reg_data["role"] == "CANDIDATE"

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": test_email,
            "password": password,
        },
    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    profile_response = client.get(
        "/api/v1/candidate/profile",
        headers=headers,
    )

    assert profile_response.status_code == 200

    profile_data = profile_response.json()

    assert profile_data["email"] == test_email
    assert "profile_percentage" in profile_data


def test_technical_assessments_endpoint(isolated_db):
    """Verify seeded assessments are available to a candidate."""

    headers = register_candidate_and_get_headers()

    response = client.get(
        "/api/v1/assessments",
        headers=headers,
    )

    assert response.status_code == 200

    assessments = response.json()

    assert len(assessments) >= 5

    technologies = [
        assessment["technology"]
        for assessment in assessments
    ]

    assert "Python" in technologies
    assert "React" in technologies


def test_admin_analytics_endpoint(isolated_db):
    """Verify admin platform analytics endpoint."""

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.ADMIN_EMAIL,
            "password": settings.ADMIN_PASSWORD,
        },
    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    analytics_response = client.get(
        "/api/v1/admin/analytics",
        headers=headers,
    )

    assert analytics_response.status_code == 200

    stats = analytics_response.json()

    assert "total_users" in stats
    assert stats["total_users"] >= 1

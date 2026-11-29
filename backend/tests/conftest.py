
import os
import tempfile
import uuid
from pathlib import Path

# This conftest also protects runs launched with backend/ as the pytest root,
# where the repository-level conftest may not be loaded. Set the guard before
# importing application settings or app.main.
_TEST_ROOT = Path(tempfile.gettempdir()) / f"skillsphere-backend-pytest-{os.getpid()}-{uuid.uuid4().hex}"
os.environ.update(
    {
        "APP_ENV": "test",
        "DATABASE_HOST": "127.0.0.1",
        "DATABASE_PORT": "1",
        "DATABASE_NAME": "skillsphere_test_guard",
        "DATABASE_USER": "synthetic_test_user",
        "DATABASE_PASSWORD": "synthetic_test_password",
        "DATABASE_URL": "mysql+pymysql://synthetic_test_user:synthetic_test_password@127.0.0.1:1/skillsphere_test_guard?charset=utf8mb4",
        "DATABASE_SSL_CA": "",
        "SECRET_KEY": "pytest-only-synthetic-signing-key",
        "ADMIN_NAME": "Synthetic Test Admin",
        "ADMIN_EMAIL": "skillsphere-admin@example.com",
        "ADMIN_PASSWORD": "pytest-only-synthetic-admin-password",
        "FRONTEND_BASE_URL": "http://localhost:5173",
        "ENABLE_STARTUP_SEEDING": "false",
        "ENABLE_RECORDING_CLEANUP": "false",
        "UPLOAD_DIR": str(_TEST_ROOT / "uploads"),
        "STORAGE_BACKEND": "local",
        "CLOUDINARY_CLOUD_NAME": "",
        "CLOUDINARY_API_KEY": "",
        "CLOUDINARY_API_SECRET": "",
        "AWS_ACCESS_KEY_ID": "",
        "AWS_SECRET_ACCESS_KEY": "",
        "AWS_S3_BUCKET_NAME": "",
        "AI_API_KEY": "",
        "GEMINI_API_KEY": "",
        "OPENAI_API_KEY": "",
        "EMAIL_MODE": "development",
        "SMTP_HOST": "",
        "SMTP_USER": "",
        "SMTP_PASSWORD": "",
    }
)

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

import app.models  # Register all SQLAlchemy models

from app.database.base import Base
from app.database.session import SessionLocal, get_db
from app.core.config import settings
from app.main import app
from app.services.init_db import init_db


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    """
    Provide an isolated SQLite database for tests.

    - Never connects to the configured production database.
    - Creates all registered application tables.
    - Seeds the initial admin, skills and assessments.
    - Redirects API dependencies and direct SessionLocal calls.
    - Restores the original database binding after the test.
    """

    database_path = tmp_path / "skillsphere_test.db"

    test_engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={
            "check_same_thread": False,
            "timeout": 20,
        },
    )

    original_session_config = SessionLocal.kw.copy()
    original_dependency_overrides = app.dependency_overrides.copy()

    test_session_factory = sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False,
    )

    try:
        # Keep even the seeded Admin synthetic; never copy configured account
        # values into a test database.
        monkeypatch.setattr(settings, "ADMIN_NAME", "Synthetic Test Admin")
        monkeypatch.setattr(settings, "ADMIN_EMAIL", "skillsphere-admin@example.com")
        monkeypatch.setattr(settings, "ADMIN_PASSWORD", "pytest-only-synthetic-admin-password")
        monkeypatch.setattr(settings, "SECRET_KEY", "pytest-only-synthetic-signing-key")

        Base.metadata.create_all(bind=test_engine)

        # Redirect direct SessionLocal() calls to SQLite.
        SessionLocal.configure(bind=test_engine)

        # Redirect FastAPI database dependencies to SQLite.
        def override_get_db():
            db = test_session_factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db

        # Seed the isolated database with required initial data.
        with test_session_factory() as db:
            init_db(db)

        yield test_session_factory

    finally:
        # Restore original application dependency overrides.
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_dependency_overrides)

        # Restore the original SessionLocal configuration.
        SessionLocal.configure(**original_session_config)

        test_engine.dispose()

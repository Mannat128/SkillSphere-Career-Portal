"""Process-wide safety defaults for pytest runs from the repository root.

Set these before test modules import the application. The deliberately
unreachable loopback database target prevents an accidental SessionLocal use
from reaching any configured TiDB or MySQL service.
"""

import os
import tempfile
import uuid
from pathlib import Path


_TEST_ROOT = Path(tempfile.gettempdir()) / f"skillsphere-pytest-{os.getpid()}-{uuid.uuid4().hex}"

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

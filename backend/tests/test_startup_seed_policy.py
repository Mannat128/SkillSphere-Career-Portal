"""SQLite-only coverage for the explicit, additive Admin bootstrap helper."""

from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.models.user import User, UserRole
from app.services import init_db as seed_service


@pytest.fixture
def bootstrap_db():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        yield db
    engine.dispose()


def configure_synthetic_admin(monkeypatch):
    monkeypatch.setattr(
        seed_service,
        "settings",
        SimpleNamespace(
            ADMIN_EMAIL="initial-admin@example.test",
            ADMIN_NAME="Synthetic Initial Admin",
            ADMIN_PASSWORD="synthetic-only-password",
        ),
    )
    monkeypatch.setattr(seed_service, "get_password_hash", lambda _value: "synthetic-hash")


def test_admin_bootstrap_creates_only_missing_admin(bootstrap_db, monkeypatch):
    configure_synthetic_admin(monkeypatch)

    admin = seed_service.ensure_initial_admin(bootstrap_db)

    assert admin.role == UserRole.ADMIN
    assert admin.email == "initial-admin@example.test"
    assert admin.hashed_password == "synthetic-hash"
    assert admin.is_active is True
    assert admin.is_verified is True
    assert bootstrap_db.query(User).count() == 1


def test_admin_bootstrap_preserves_existing_admin(bootstrap_db, monkeypatch):
    configure_synthetic_admin(monkeypatch)
    existing = User(
        email="initial-admin@example.test",
        full_name="Existing Admin Name",
        hashed_password="existing-hash",
        role=UserRole.ADMIN,
        is_active=True,
        is_verified=True,
    )
    bootstrap_db.add(existing)
    bootstrap_db.commit()

    returned = seed_service.ensure_initial_admin(bootstrap_db)

    assert returned.id == existing.id
    assert returned.full_name == "Existing Admin Name"
    assert returned.hashed_password == "existing-hash"
    assert bootstrap_db.query(User).count() == 1


def test_admin_bootstrap_refuses_to_take_over_non_admin_account(bootstrap_db, monkeypatch):
    configure_synthetic_admin(monkeypatch)
    candidate = User(
        email="initial-admin@example.test",
        full_name="Synthetic Candidate",
        hashed_password="existing-hash",
        role=UserRole.CANDIDATE,
        is_active=True,
    )
    bootstrap_db.add(candidate)
    bootstrap_db.commit()

    with pytest.raises(RuntimeError, match="non-Admin account"):
        seed_service.ensure_initial_admin(bootstrap_db)

    assert bootstrap_db.query(User).count() == 1
    assert candidate.role == UserRole.CANDIDATE

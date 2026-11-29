import json
from urllib.parse import urlsplit

import pytest
from pydantic import ValidationError

from app.core.config import (
    CURRENT_VERCEL_PREVIEW_FRONTEND_ORIGIN,
    PRODUCTION_FRONTEND_ORIGIN,
    VERCEL_PREVIEW_ORIGIN_REGEX,
    VERCEL_PREVIEW_FRONTEND_ORIGIN,
    Settings,
)


def make_settings(**overrides):
    values = {
        "APP_ENV": "production",
        "DATABASE_HOST": "tidb.example.invalid",
        "DATABASE_PORT": 4000,
        "DATABASE_NAME": "synthetic_portal",
        "DATABASE_USER": "synthetic_user",
        "DATABASE_PASSWORD": "synthetic_password",
        "DATABASE_SSL_CA": "/synthetic/tidb-ca.pem",
        "SECRET_KEY": "synthetic-test-signing-key",
        "ADMIN_NAME": "Synthetic Admin",
        "ADMIN_EMAIL": "synthetic-admin@example.test",
        "ADMIN_PASSWORD": "synthetic-admin-password",
        "FRONTEND_BASE_URL": "https://skillsphere.example.test",
        # Keep tests independent from machine-level environment variables.
        "ENABLE_STARTUP_SEEDING": None,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def make_cors_asgi_app():
    """Build the project's CORS middleware policy without starting the app."""
    from starlette.middleware.cors import CORSMiddleware

    settings = make_settings()
    return CORSMiddleware(
        lambda *_args: None,
        allow_origins=settings.ALLOWED_CORS_ORIGINS,
        allow_origin_regex=VERCEL_PREVIEW_ORIGIN_REGEX,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "::1", "0.0.0.0", "db.localhost"])
def test_production_rejects_loopback_database_hosts(host):
    with pytest.raises(ValidationError, match="remote database host"):
        make_settings(DATABASE_HOST=host)


def test_production_database_url_uses_explicit_remote_environment_coordinates():
    settings = make_settings()
    parsed = urlsplit(settings.DATABASE_URL)

    assert parsed.scheme == "mysql+pymysql"
    assert parsed.hostname == "tidb.example.invalid"
    assert parsed.port == 4000
    assert parsed.path == "/synthetic_portal"


def test_required_database_coordinates_cannot_fall_back_to_local_defaults(monkeypatch):
    # Pydantic Settings reads process environment variables even when
    # _env_file=None. Remove the real host so this test verifies that the
    # DATABASE_HOST field is genuinely required.
    monkeypatch.delenv("DATABASE_HOST", raising=False)

    values = {
        "APP_ENV": "production",
        "DATABASE_PORT": 4000,
        "DATABASE_NAME": "synthetic_portal",
        "DATABASE_USER": "synthetic_user",
        "DATABASE_PASSWORD": "synthetic_password",
        "DATABASE_SSL_CA": "/synthetic/tidb-ca.pem",
        "SECRET_KEY": "synthetic-test-signing-key",
        "ADMIN_NAME": "Synthetic Admin",
        "ADMIN_EMAIL": "synthetic-admin@example.test",
        "ADMIN_PASSWORD": "synthetic-admin-password",
        "FRONTEND_BASE_URL": "https://skillsphere.example.test",
    }
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **values)


def test_production_origin_survives_a_render_cors_override():
    settings = make_settings(CORS_ORIGINS=["https://preview.example.test"])

    assert settings.ALLOWED_CORS_ORIGINS.count(PRODUCTION_FRONTEND_ORIGIN) == 1
    assert settings.ALLOWED_CORS_ORIGINS.count(VERCEL_PREVIEW_FRONTEND_ORIGIN) == 1
    assert settings.ALLOWED_CORS_ORIGINS.count(CURRENT_VERCEL_PREVIEW_FRONTEND_ORIGIN) == 1
    assert "https://preview.example.test" in settings.ALLOWED_CORS_ORIGINS


def test_frontend_origins_preserve_local_and_both_vercel_deployments():
    settings = make_settings()

    assert "http://localhost:5173" in settings.ALLOWED_CORS_ORIGINS
    assert "http://127.0.0.1:3000" in settings.ALLOWED_CORS_ORIGINS
    assert PRODUCTION_FRONTEND_ORIGIN in settings.ALLOWED_CORS_ORIGINS
    assert VERCEL_PREVIEW_FRONTEND_ORIGIN in settings.ALLOWED_CORS_ORIGINS
    assert CURRENT_VERCEL_PREVIEW_FRONTEND_ORIGIN in settings.ALLOWED_CORS_ORIGINS


def test_cors_preflight_allows_project_preview_origins_for_required_endpoints():
    from starlette.datastructures import Headers
    app = make_cors_asgi_app()

    origins = [
        "https://skill-sphere-career-portal-l87hs5fpi-mannat128s-projects.vercel.app",
        "https://skill-sphere-career-portal-ab12cd34e-mannat128s-projects.vercel.app",
        "https://skill-sphere-career-portal-ff6otbgaf-mannat128s-projects.vercel.app",
        "https://skill-sphere-career-portal-6c48dtcm6-mannat128s-projects.vercel.app",
    ]
    paths = ["/api/v1/auth/login", "/api/v1/assistant/guest-session"]

    for origin in origins:
        for path in paths:
            response = app.preflight_response(Headers({
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            }))
            assert response.status_code == 200, (origin, path)
            assert response.headers["access-control-allow-origin"] == origin
            assert response.headers["access-control-allow-credentials"] == "true"
            assert "POST" in response.headers["access-control-allow-methods"]
            assert "OPTIONS" in response.headers["access-control-allow-methods"]
            allowed_headers = response.headers["access-control-allow-headers"].lower()
            assert "authorization" in allowed_headers
            assert "content-type" in allowed_headers


def test_cors_preflight_rejects_unrelated_origins():
    from starlette.datastructures import Headers
    app = make_cors_asgi_app()

    origins = [
        "https://different-project-ab12cd34e-mannat128s-projects.vercel.app",
        "https://skill-sphere-career-portal-ab12cd34e-other-team.vercel.app",
        "https://skill-sphere-career-portal-ab12cd34e-mannat128s-projects.vercel.com",
        "http://skill-sphere-career-portal-ab12cd34e-mannat128s-projects.vercel.app",
        "https://skill-sphere-career-portal-.mannat128s-projects.vercel.app",
        "https://skill-sphere-career-portal-ab12cd34e-mannat128s-projects.vercel.app.attacker.test",
    ]

    for origin in origins:
        response = app.preflight_response(Headers({
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        }))
        assert response.status_code == 400, origin
        assert "access-control-allow-origin" not in response.headers


def test_fastapi_cors_middleware_uses_anchored_project_regex_and_credentials():
    from pathlib import Path

    app_source = Path(__file__).parents[1] / "app" / "main.py"
    app_text = app_source.read_text(encoding="utf-8")
    cors_source = Path(__file__).parents[1] / "app" / "core" / "cors.py"
    cors_text = cors_source.read_text(encoding="utf-8")
    assert "allow_origins=settings.ALLOWED_CORS_ORIGINS" in app_text
    assert "allow_origin_regex=VERCEL_PREVIEW_ORIGIN_REGEX" in app_text
    assert "wrap_with_global_cors" in app_text
    assert "allow_credentials=True" in cors_text
    assert "allow_methods=[\"*\"]" in cors_text
    assert "allow_headers=[\"*\"]" in cors_text
    assert app_text.index("app.include_router(") < app_text.index("app = wrap_with_global_cors(")


def test_global_cors_adds_headers_to_unhandled_500_responses():
    from types import SimpleNamespace
    from starlette.datastructures import Headers

    from app.core.cors import wrap_with_global_cors

    origin = (
        "https://skill-sphere-career-portal-4hlrnd0bb-"
        "mannat128s-projects.vercel.app"
    )
    cors_app = wrap_with_global_cors(
        SimpleNamespace(router=None, dependency_overrides={}, state=SimpleNamespace()),
        allow_origins=[],
        allow_origin_regex=VERCEL_PREVIEW_ORIGIN_REGEX,
    )
    response_message = {"type": "http.response.start", "status": 500, "headers": []}
    request_headers = Headers({"origin": origin})
    sent_messages = []

    async def send(message):
        sent_messages.append(message)

    # Call the middleware's response hook directly. This checks the exact
    # headers on a framework-generated 500 without starting a Windows event
    # loop or a TCP/Proactor socket pair.
    response = cors_app.send(response_message, send, request_headers)
    with pytest.raises(StopIteration):
        response.send(None)

    response_headers = dict(sent_messages[0]["headers"])
    assert sent_messages[0]["status"] == 500
    assert response_headers[b"access-control-allow-origin"] == origin.encode()
    assert response_headers[b"access-control-allow-credentials"] == b"true"


def test_vercel_rewrites_client_side_routes_to_spa_entrypoint():
    from pathlib import Path

    config_path = Path(__file__).parents[2] / "frontend" / "vercel.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))

    assert {"source": "/(.*)", "destination": "/index.html"} in config["rewrites"]


def test_liveness_and_readiness_health_checks_do_not_misreport_database_state(monkeypatch):
    import importlib
    import os
    from fastapi import HTTPException

    # Importing the application module normally creates upload directories.
    # Keep this unit test filesystem-neutral and do not enter app lifespan.
    monkeypatch.setattr(os, "makedirs", lambda *_args, **_kwargs: None)
    main = importlib.import_module("backend.app.main")

    class HealthyDatabase:
        statement = None

        def execute(self, statement):
            self.statement = str(statement)
            return 1

    class UnavailableDatabase:
        def execute(self, _statement):
            raise RuntimeError("synthetic DB failure with private details")

    assert main.health_check() == {"status": "healthy"}

    healthy_db = HealthyDatabase()
    assert main.readiness_check(healthy_db) == {
        "status": "ready",
        "database": "connected",
    }
    assert healthy_db.statement == "SELECT 1 FROM users LIMIT 0"

    with pytest.raises(HTTPException) as error:
        main.readiness_check(UnavailableDatabase())
    assert error.value.status_code == 503
    assert error.value.detail == {
        "status": "not_ready",
        "database": "unavailable",
    }
    assert "private details" not in str(error.value.detail)


def test_login_origin_is_accepted_by_cors_policy():
    app = make_cors_asgi_app()
    assert app.is_allowed_origin(CURRENT_VERCEL_PREVIEW_FRONTEND_ORIGIN)
    assert app.allow_credentials is True


def test_latest_vercel_deployment_origin_is_accepted_for_login_preflight():
    from starlette.datastructures import Headers

    origin = (
        "https://skill-sphere-career-portal-l87hs5fpi-"
        "mannat128s-projects.vercel.app"
    )
    app = make_cors_asgi_app()

    assert app.is_allowed_origin(origin)
    response = app.preflight_response(Headers({
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type",
    }))

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["access-control-allow-credentials"] == "true"


def test_development_can_still_use_local_database():
    settings = make_settings(APP_ENV="development", DATABASE_HOST="localhost")

    assert urlsplit(settings.DATABASE_URL).hostname == "localhost"



def test_fastapi_cors_middleware_includes_production_origin():
    from pathlib import Path

    main_source = Path(__file__).parents[1] / "app" / "main.py"
    assert "allow_origins=settings.ALLOWED_CORS_ORIGINS" in main_source.read_text(encoding="utf-8")
    assert PRODUCTION_FRONTEND_ORIGIN in make_settings().ALLOWED_CORS_ORIGINS



def test_blank_app_environment_is_rejected():
    with pytest.raises(ValidationError, match="APP_ENV"):
        make_settings(APP_ENV=" ")


def test_production_requires_explicit_database_ca():
    with pytest.raises(ValidationError, match="DATABASE_SSL_CA"):
        make_settings(DATABASE_SSL_CA=None)


@pytest.mark.parametrize(
    "frontend_url",
    [
        "http://localhost:5173",
        "https://localhost",
        "https://127.0.0.1",
        "https://user:password@skillsphere.example.test",
        "not-a-url",
    ],
)
def test_production_rejects_unsafe_frontend_reset_url(frontend_url):
    with pytest.raises(ValidationError, match="FRONTEND_BASE_URL"):
        make_settings(FRONTEND_BASE_URL=frontend_url)


def test_development_can_use_local_frontend_reset_url():
    settings = make_settings(
        APP_ENV="development",
        DATABASE_HOST="localhost",
        FRONTEND_BASE_URL="http://localhost:5173",
    )

    assert settings.FRONTEND_BASE_URL == "http://localhost:5173"


def test_startup_seeding_defaults_to_development_only():
    assert make_settings(APP_ENV="development").startup_seeding_enabled is True
    assert make_settings(APP_ENV="test").startup_seeding_enabled is True
    assert make_settings(APP_ENV="production").startup_seeding_enabled is False
    with pytest.raises(ValidationError, match="ENABLE_STARTUP_SEEDING"):
        make_settings(APP_ENV="production", ENABLE_STARTUP_SEEDING=True)


def test_production_startup_seed_gate_does_not_open_a_database_session(monkeypatch):
    import importlib
    from types import SimpleNamespace

    main = importlib.import_module("backend.app.main")
    monkeypatch.setattr(
        main,
        "settings",
        SimpleNamespace(startup_seeding_enabled=False),
    )

    def forbidden_session():
        raise AssertionError("disabled startup seeding must not open a DB session")

    monkeypatch.setattr(main, "SessionLocal", forbidden_session)
    monkeypatch.setattr(
        main,
        "init_db",
        lambda _db: (_ for _ in ()).throw(
            AssertionError("disabled startup seeding must not call init_db")
        ),
    )

    main.initialize_startup_data_if_enabled()


def test_database_driver_enables_ca_and_hostname_verification():
    from app.database.tls import database_engine_options

    settings = make_settings(DATABASE_SSL_CA="/etc/secrets/isrgrootx1.pem")

    assert database_engine_options(settings.DATABASE_SSL_CA) == {
        "connect_args": {
            "ssl_ca": "/etc/secrets/isrgrootx1.pem",
            "ssl_verify_cert": True,
            "ssl_verify_identity": True,
        }
    }


def test_development_without_ca_keeps_local_connection_options():
    from app.database.tls import database_engine_options

    settings = make_settings(
        APP_ENV="development",
        DATABASE_HOST="localhost",
        DATABASE_SSL_CA=None,
    )

    assert database_engine_options(settings.DATABASE_SSL_CA) == {"connect_args": {}}


def test_alembic_uses_shared_tls_options_without_opening_a_connection():
    from app.database.tls import database_engine_options

    settings = make_settings(DATABASE_SSL_CA="/render-secret/isrgrootx1.pem")
    options = database_engine_options(settings.DATABASE_SSL_CA)

    # These are the exact kwargs passed to Alembic's engine_from_config.
    assert options["connect_args"] == {
        "ssl_ca": "/render-secret/isrgrootx1.pem",
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    }

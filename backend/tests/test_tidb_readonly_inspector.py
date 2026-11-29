from contextlib import contextmanager

import pytest

from backend.scripts import inspect_tidb_readonly as inspector
from backend.scripts.inspect_tidb_readonly import load_inspection_config


def make_env(ca_path):
    return {
        "APP_ENV": "production",
        "DATABASE_HOST": "gateway01.tidb.example.test",
        "DATABASE_PORT": "4000",
        "DATABASE_NAME": "skillsphere",
        "DATABASE_USER": "full.user@cluster",
        "DATABASE_PASSWORD": "synthetic-password",
        "DATABASE_SSL_CA": str(ca_path),
    }


def test_inspector_accepts_explicit_production_target_and_full_username(tmp_path):
    ca = tmp_path / "isrgrootx1.pem"
    ca.write_text("synthetic test certificate placeholder", encoding="utf-8")

    config = load_inspection_config(make_env(ca))

    assert config.database == "skillsphere"
    assert config.port == 4000
    assert config.username == "full.user@cluster"
    assert config.ca_path == str(ca)


@pytest.mark.parametrize(
    "override, message",
    [
        ({"APP_ENV": "development"}, "APP_ENV must be production"),
        ({"DATABASE_NAME": "skillsphere_portal"}, "DATABASE_NAME must be skillsphere"),
        ({"DATABASE_PORT": "3306"}, "DATABASE_PORT must be 4000"),
        ({"DATABASE_HOST": "localhost"}, "non-local TiDB hostname"),
        ({"DATABASE_HOST": "127.0.0.1"}, "loopback or unspecified"),
        ({"DATABASE_HOST": "::1"}, "loopback or unspecified"),
        ({"DATABASE_HOST": "0.0.0.0"}, "loopback or unspecified"),
        ({"DATABASE_SSL_CA": ""}, "Missing required"),
    ],
)
def test_inspector_fails_closed_for_wrong_target_or_missing_tls(tmp_path, override, message):
    ca = tmp_path / "ca.pem"
    ca.write_text("synthetic test certificate placeholder", encoding="utf-8")
    environ = make_env(ca)
    environ.update(override)

    with pytest.raises(ValueError, match=message):
        load_inspection_config(environ)


def test_inspector_rejects_unavailable_ca_file(tmp_path):
    environ = make_env(tmp_path / "missing.pem")

    with pytest.raises(ValueError, match="readable CA certificate"):
        load_inspection_config(environ)


def test_inspection_uses_verified_tls_and_only_select_queries(tmp_path, monkeypatch):
    ca = tmp_path / "ca.pem"
    ca.write_text("synthetic test certificate placeholder", encoding="utf-8")
    config = load_inspection_config(make_env(ca))
    calls = []
    engine_calls = {}

    class Result:
        def __init__(self, values):
            self.values = values

        def one(self):
            return self.values[0]

        def scalars(self):
            return self

        def all(self):
            return self.values

    class FakeConnection:
        def execute(self, statement):
            sql = str(statement).strip()
            calls.append(sql)
            if sql == "SELECT DATABASE(), VERSION()":
                return Result([("skillsphere", "TiDB-v8.5.0")])
            if "information_schema.tables" in sql:
                return Result(["alembic_version", "users"])
            if sql == "SELECT version_num FROM alembic_version ORDER BY version_num":
                return Result(["c6f0e1a2d934"])
            raise AssertionError("Unexpected inspection SQL")

    class FakeEngine:
        @contextmanager
        def connect(self):
            yield FakeConnection()

        def dispose(self):
            pass

    def fake_create_engine(url, **kwargs):
        engine_calls["url"] = url
        engine_calls.update(kwargs)
        return FakeEngine()

    monkeypatch.setattr(inspector, "ensure_nonlocal_resolution", lambda _config: None)
    monkeypatch.setattr(inspector, "create_engine", fake_create_engine)
    result = inspector.inspect_database(config)

    assert result["database_name"] == "skillsphere"
    assert result["server_version"] == "TiDB-v8.5.0"
    assert result["tables"] == ["alembic_version", "users"]
    assert result["version_nums"] == ["c6f0e1a2d934"]
    assert result["users_exists"] is True
    assert engine_calls["connect_args"] == {
        "ssl_ca": str(ca),
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
        "connect_timeout": 10,
    }
    assert all(sql.upper().startswith("SELECT ") for sql in calls)


def test_inspector_rejects_hostnames_that_resolve_to_localhost(tmp_path, monkeypatch):
    ca = tmp_path / "ca.pem"
    ca.write_text("synthetic test certificate placeholder", encoding="utf-8")
    config = load_inspection_config(make_env(ca))
    monkeypatch.setattr(
        inspector.socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [(None, None, None, None, ("127.0.0.1", 4000))],
    )

    with pytest.raises(ValueError, match="resolves to a loopback"):
        inspector.ensure_nonlocal_resolution(config)

"""Read-only TiDB schema inspection using process environment only.

This script deliberately does not load backend/.env. It will connect only to a
non-loopback host when all production target and TLS variables validate.
"""

from __future__ import annotations

import ipaddress
import os
import re
import socket
import sys
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.pool import NullPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database.tls import database_engine_options  # noqa: E402


@dataclass(frozen=True)
class InspectionConfig:
    host: str
    port: int
    database: str
    username: str
    password: str
    ca_path: str


REQUIRED_ENV = (
    "APP_ENV",
    "DATABASE_HOST",
    "DATABASE_PORT",
    "DATABASE_NAME",
    "DATABASE_USER",
    "DATABASE_PASSWORD",
    "DATABASE_SSL_CA",
)


def load_inspection_config(environ=None) -> InspectionConfig:
    """Validate explicit process variables; never consult dotenv files."""
    values = os.environ if environ is None else environ
    missing = [name for name in REQUIRED_ENV if not str(values.get(name, "")).strip()]
    if missing:
        raise ValueError("Missing required process environment variable(s): " + ", ".join(missing))
    if str(values["APP_ENV"]).strip().lower() != "production":
        raise ValueError("APP_ENV must be production")
    if str(values["DATABASE_NAME"]).strip() != "skillsphere":
        raise ValueError("DATABASE_NAME must be skillsphere")
    try:
        port = int(values["DATABASE_PORT"])
    except (TypeError, ValueError):
        raise ValueError("DATABASE_PORT must be 4000") from None
    if port != 4000:
        raise ValueError("DATABASE_PORT must be 4000")

    host = str(values["DATABASE_HOST"]).strip().strip("[]").rstrip(".")
    normalized_host = host.casefold()
    if not host or normalized_host == "localhost" or normalized_host.endswith(".localhost"):
        raise ValueError("DATABASE_HOST must be a non-local TiDB hostname")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and (address.is_loopback or address.is_unspecified):
        raise ValueError("DATABASE_HOST must not be a loopback or unspecified address")

    ca_path = str(values["DATABASE_SSL_CA"]).strip()
    ca_file = Path(ca_path).expanduser()
    if not ca_file.is_file() or not os.access(ca_file, os.R_OK):
        raise ValueError("DATABASE_SSL_CA must point to a readable CA certificate file")

    return InspectionConfig(
        host=host,
        port=port,
        database="skillsphere",
        username=str(values["DATABASE_USER"]),  # Preserve the full TiDB username.
        password=str(values["DATABASE_PASSWORD"]),
        ca_path=str(ca_file),
    )


def inspect_database(config: InspectionConfig) -> dict:
    """Run only SELECTs for identity, table names, migration version and users."""
    ensure_nonlocal_resolution(config)
    engine_options = database_engine_options(config.ca_path)
    engine_options["connect_args"] = {
        **engine_options["connect_args"],
        "connect_timeout": 10,
    }
    engine = create_engine(
        URL.create(
            "mysql+pymysql",
            username=config.username,
            password=config.password,
            host=config.host,
            port=config.port,
            database=config.database,
            query={"charset": "utf8mb4"},
        ),
        **engine_options,
        poolclass=NullPool,
        echo=False,
    )
    try:
        with engine.connect() as conn:
            database_name, server_version = conn.execute(
                text("SELECT DATABASE(), VERSION()")
            ).one()
            if database_name != "skillsphere":
                raise RuntimeError("Server-selected database did not match skillsphere")
            tables = conn.execute(
                text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE' "
                    "ORDER BY table_name"
                )
            ).scalars().all()
            table_set = set(tables)
            alembic_exists = "alembic_version" in table_set
            versions = []
            if alembic_exists:
                versions = conn.execute(
                    text("SELECT version_num FROM alembic_version ORDER BY version_num")
                ).scalars().all()
            return {
                "database_name": database_name,
                "server_version": server_version,
                "tables": sorted(table_set),
                "alembic_version_exists": alembic_exists,
                "version_nums": [str(version) for version in versions],
                "users_exists": "users" in table_set,
            }
    finally:
        engine.dispose()


def ensure_nonlocal_resolution(config: InspectionConfig) -> None:
    """Reject host aliases that resolve to loopback before opening a socket."""
    try:
        records = socket.getaddrinfo(config.host, config.port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise ValueError("DATABASE_HOST did not resolve") from None
    addresses = {record[4][0] for record in records}
    if not addresses:
        raise ValueError("DATABASE_HOST did not resolve")
    for value in addresses:
        try:
            address = ipaddress.ip_address(value)
        except ValueError:
            continue
        if address.is_loopback or address.is_unspecified:
            raise ValueError("DATABASE_HOST resolves to a loopback or unspecified address")


def _safe_connection_error(exc: Exception, config: InspectionConfig) -> str:
    original = getattr(exc, "orig", None)
    args = getattr(original, "args", ())
    if args:
        code = args[0] if isinstance(args[0], (int, str)) else "DBAPI"
        message = str(args[1]) if len(args) > 1 else str(args[0])
    else:
        code, message = "ERROR", type(exc).__name__
    for secret in (config.username, config.password, config.host, config.ca_path):
        if secret:
            message = message.replace(secret, "[REDACTED]")
    message = re.sub(r"(?i)(mysql\+pymysql://)[^\s]+", r"\1[REDACTED]", message)
    return f"{type(exc).__name__}; code={code}; message={message}"


def main() -> int:
    try:
        config = load_inspection_config()
    except Exception as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    try:
        result = inspect_database(config)
    except Exception as exc:
        print("READ-ONLY INSPECTION FAILED: " + _safe_connection_error(exc, config), file=sys.stderr)
        return 1

    print("Database:", result["database_name"])
    print("TiDB server version:", result["server_version"])
    print("Existing tables ({}):".format(len(result["tables"])))
    for table in result["tables"]:
        print(" -", table)
    print("alembic_version exists:", result["alembic_version_exists"])
    print("version_num:", ", ".join(result["version_nums"]) if result["version_nums"] else "<none>")
    print("users table exists:", result["users_exists"])
    if not result["tables"]:
        print("Database state: EMPTY")
    elif result["alembic_version_exists"]:
        print("Database state: MIGRATION HISTORY PRESENT; compare version and tables with project head")
    else:
        print("Database state: TABLES PRESENT WITHOUT ALEMBIC HISTORY")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

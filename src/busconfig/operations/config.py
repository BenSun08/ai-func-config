"""Single-user Compose deployment. Development never reads release secret files."""

import os
import re
import stat
from pathlib import Path

from busconfig.settings import SettingsError, load_settings

SECRETS = Path("/run/secrets")
DATA = Path("/var/lib/busconfig")
ALLOWED = frozenset(
    {
        "BUSCONFIG_ENV",
        "BUSCONFIG_IMAGE",
        "BUSCONFIG_ACCESS",
        "BUSCONFIG_DATA_DIR",
        "BUSCONFIG_INSTANCE_ID",
        "BUSCONFIG_MODEL_MODE",
        "BUSCONFIG_MODEL_NAME",
        "BUSCONFIG_MODEL_BASE_URL",
    }
)


def deployment(environ):
    return (
        environ.get("BUSCONFIG_ENV", "development") not in {"development", "test"}
        or "BUSCONFIG_INSTANCE_ID" in environ
        or "BUSCONFIG_IMAGE" in environ
        or "BUSCONFIG_ACCESS" in environ
    )


def validate(settings, environ):
    """Only the recorded data volume, loopback profile and selected instance."""
    if (
        settings.env != "production"
        or settings.data_dir != DATA
        or environ.get("BUSCONFIG_ACCESS") != "loopback"
        or not re.fullmatch("[a-f0-9]{32}", environ.get("BUSCONFIG_INSTANCE_ID", ""))
        or not re.fullmatch("sha256:[a-f0-9]{64}", environ.get("BUSCONFIG_IMAGE", ""))
        or any(k.startswith("BUSCONFIG_") and k not in ALLOWED for k in environ)
    ):
        raise SettingsError("Invalid isolated release configuration")
    if settings.model_mode == "disabled":
        if settings.model_name is None and settings.model_base_url is None:
            return
    if settings.model_mode == "http":
        from busconfig.models.endpoint import Endpoint, ModelFailure

        try:
            Endpoint(settings, None)
            return
        except ModelFailure:
            pass
    raise SettingsError("Invalid isolated model profile")


def _read(name):
    """Bounded, fixed-name mounts. No default or environment value."""
    try:
        fd = os.open(SECRETS / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            if stat.S_ISREG(os.fstat(fd).st_mode):
                raw = stream.read(66).removesuffix(b"\n")
                if re.fullmatch(b"[a-f0-9]{64}", raw) and len(set(raw)) >= 10:
                    return raw.decode("ascii")
    except OSError:
        pass
    raise SettingsError("Invalid release credential file")


def reviewer():
    load_settings()
    token = _read("reviewer")
    if token == _read("database"):
        raise SettingsError("Release credentials must be distinct")
    return token


def database():
    from busconfig.persistence.migrate import Database

    load_settings()
    db = Database(f"postgresql://busconfig:{_read('database')}@db:5432/busconfig")
    verify_database(db, os.environ["BUSCONFIG_INSTANCE_ID"])
    return db


def verify_database(db, instance):
    from busconfig.persistence.migrate import SchemaError

    with db.connect() as c:
        row = c.execute(
            """SELECT shobj_description(d.oid, 'pg_database') AS marker
                 FROM pg_catalog.pg_database d, pg_catalog.pg_roles r
                WHERE d.datname=current_database() AND current_database()='busconfig'
                  AND r.rolname=current_user AND current_user='busconfig'
                  AND NOT (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication)
                  AND current_setting('server_version_num')::int / 10000 = 16"""
        ).fetchone()
        if not row or row["marker"] != "busconfig:isolated:v1:" + instance:
            raise SchemaError("DATABASE_INSTANCE_MISMATCH")

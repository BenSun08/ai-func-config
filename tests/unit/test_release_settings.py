"""The release has no raw-credential, remote database or externally shared mode."""

import os
import secrets
from importlib.metadata import version

import pytest

from busconfig.api.auth import Accounts
from busconfig.persistence.migrate import Database, SchemaError
from busconfig.settings import SettingsError, load_settings


def release(**overrides):
    return {
        "BUSCONFIG_ENV": "production",
        "BUSCONFIG_INSTANCE_ID": "a3" * 16,
        "BUSCONFIG_IMAGE": "sha256:" + "a1" * 32,
        "BUSCONFIG_ACCESS": "loopback",
        "BUSCONFIG_DATA_DIR": "/var/lib/busconfig",
        "BUSCONFIG_MODEL_MODE": "disabled",
        **overrides,
    }


def test_operational_package_has_a_new_version():
    assert version("ai-func-config") == "0.1.1"


@pytest.mark.parametrize(
    "change",
    [
        {"BUSCONFIG_DATA_DIR": "runtime/development"},
        {"BUSCONFIG_ENV": "development"},
        {"BUSCONFIG_ACCESS": "shared"},
        {"BUSCONFIG_IMAGE": "busconfig:latest"},
        {"BUSCONFIG_INSTANCE_ID": "../old"},
        {"BUSCONFIG_MODEL_MODE": "fake"},
        {"BUSCONFIG_DATABASE_URL": "postgresql://user:placeholder@127.0.0.1/demo"},
        {"BUSCONFIG_REVIEWER_TOKEN": "a" * 48},
        {
            "BUSCONFIG_MODEL_MODE": "http",
            "BUSCONFIG_MODEL_NAME": "unregistered",
            "BUSCONFIG_MODEL_BASE_URL": "https://example.invalid/v1",
        },
        {"BUSCONFIG_MODEL_BASE_URL": "http://127.0.0.1:1/v1"},
    ],
)
def test_reject_mixed_development_and_release_settings(change):
    with pytest.raises(SettingsError) as caught:
        load_settings(release(**change))
    assert not any(len(v) >= 16 and v in str(caught.value) for v in change.values())


def test_production_requires_explicit_access_even_without_an_image():
    with pytest.raises(SettingsError):
        load_settings({"BUSCONFIG_ENV": "production"})


def test_disabled_release_can_start_without_a_model():
    settings = load_settings(release())
    assert settings.env == "production" and settings.model_mode == "disabled"


def test_only_a_pinned_local_endpoint_is_an_optional_release_profile():
    from busconfig.models.endpoint import SERVED

    profile = release(
        BUSCONFIG_MODEL_MODE="http",
        BUSCONFIG_MODEL_NAME=SERVED,
        BUSCONFIG_MODEL_BASE_URL="http://127.0.0.1:18193/v1",
    )
    assert load_settings(profile).model_name == SERVED
    for target in [
        "http://example.invalid/v1",
        "http://localhost:1/v1",
        "http://127.0.0.1:18193/v1?send=true",
    ]:
        with pytest.raises(SettingsError):
            load_settings({**profile, "BUSCONFIG_MODEL_BASE_URL": target})


@pytest.fixture
def installed(tmp_path, monkeypatch):
    from busconfig.operations import config

    for key in os.environ.copy():
        if key.startswith("BUSCONFIG_"):
            monkeypatch.delenv(key)
    for key, value in release().items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(config, "SECRETS", tmp_path)
    for name in ["database", "reviewer"]:
        (tmp_path / name).write_text(secrets.token_hex(32) + "\n")
    return tmp_path


def test_reviewer_reads_its_own_mounted_token(installed):
    token = (installed / "reviewer").read_text().strip()
    accounts = Accounts.from_env()
    assert accounts.login(token).role == "reviewer"
    assert token not in repr(accounts)
    (installed / "database").write_text(token)
    with pytest.raises(SettingsError):
        Accounts.from_env()


@pytest.mark.parametrize("value", [b"", b"replace-me", b"deadbeef" * 8, b"-" * 64, b"\xff" * 64])
def test_placeholder_or_corrupt_file_is_rejected_before_connection(installed, value):
    for name in ["database", "reviewer"]:
        (installed / name).write_bytes(value)
    for operation in [Database.from_env, Accounts.from_env]:
        with pytest.raises(SettingsError, match="credential") as error:
            operation()
        assert len(str(error.value)) < 80 and "deadbeef" not in str(error.value)


def test_reviewer_mount_rejects_symlink(installed):
    token = installed / "reviewer"
    token.rename(installed / "actual")
    token.symlink_to("actual")
    with pytest.raises(SettingsError):
        Accounts.from_env()


def test_wrong_database_instance_is_rejected_before_migration(installed, monkeypatch):
    from busconfig.operations import config

    seen = []

    def check_database(db, instance):
        seen.append((db, instance))
        raise SchemaError("DATABASE_INSTANCE_MISMATCH")

    monkeypatch.setattr(config, "verify_database", check_database)
    with pytest.raises(SchemaError, match="INSTANCE_MISMATCH"):
        Database.from_env()
    [(db, instance)] = seen
    assert instance == release()["BUSCONFIG_INSTANCE_ID"]
    assert db.url.endswith("@db:5432/busconfig")
    assert (installed / "database").read_text().strip() not in repr(db)

"""Token setup does not print secrets or read an existing service environment."""

import stat

import pytest
from scripts.local_access import create

from busconfig.api.auth import Accounts


def test_owner_only_credential_setup(tmp_path, monkeypatch, capsys):
    for role in ("REVIEWER", "EDITOR", "VIEWER"):
        monkeypatch.delenv(f"BUSCONFIG_{role}_TOKEN", raising=False)
    with pytest.raises(ValueError):
        Accounts.from_env()
    path = tmp_path / ".env.access.local"
    create(path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    key, token = path.read_text().strip().split("=")
    assert key == "BUSCONFIG_REVIEWER_TOKEN" and len(token) == 64
    monkeypatch.setenv(key, token)
    who = Accounts.from_env().login(token)
    assert who.role == "reviewer" and who.csrf
    assert token not in repr(who) and who.csrf not in repr(who)
    with pytest.raises(FileExistsError):
        create(path)
    assert path.read_text().strip() == key + "=" + token
    assert capsys.readouterr() == ("", "")

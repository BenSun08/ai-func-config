"""Check the local operator boundary before starting a real Compose project."""

import json
import subprocess

import pytest

IMAGE = "sha256:" + "1" * 64


@pytest.mark.parametrize("value", ["busconfig:v1", "sha256:00", IMAGE + "\nX=0", "", IMAGE[7:]])
def test_instance_requires_local_content_id(tmp_path, value):
    from scripts.release_files import ReleaseError
    from scripts.release_host import Target

    path = tmp_path / "active"
    with pytest.raises(ReleaseError):
        Target.create(path, value, 8000, "active")
    assert not path.exists()


@pytest.mark.parametrize("port", [-1, 0, 1, 65536, 8001.0, "8000\nX=0"])
def test_instance_rejects_bad_port_before_files(tmp_path, port):
    from scripts.release_files import ReleaseError
    from scripts.release_host import Target

    path = tmp_path / "active"
    with pytest.raises(ReleaseError):
        Target.create(path, IMAGE, port, "active")
    assert not path.exists()


@pytest.mark.parametrize("case", ["reused", "linked", "outside", "newline", "traversal", "colon"])
def test_use_new_private_linux_state_only(tmp_path, case):
    from scripts.release_files import ReleaseError
    from scripts.release_host import Target

    other = tmp_path / "other"
    other.mkdir()
    prior = other / "keep"
    prior.write_bytes(b"preserve")
    path = {
        "reused": other,
        "linked": tmp_path / "redirect",
        "outside": tmp_path / "redirect" / "child",
        "newline": tmp_path / "first\nsecond",
        "traversal": other / ".." / "new",
        "colon": tmp_path / "private:rw",
    }[case]
    (tmp_path / "redirect").symlink_to(other)
    with pytest.raises((FileExistsError, ReleaseError)):
        Target.create(path, IMAGE, 8000, "active")
    assert list(other.iterdir()) == [prior]
    assert prior.read_bytes() == b"preserve"


def test_operator_state_stays_outside_the_checkout(tmp_path, monkeypatch):
    from scripts import release_host
    from scripts.release_files import ReleaseError

    source = tmp_path / "checkout"
    source.mkdir()
    monkeypatch.setattr(release_host, "ROOT", source)
    with pytest.raises(ReleaseError, match="separate absolute path"):
        release_host.Target.create(source / "temp", IMAGE, 8000, "active")
    assert list(source.iterdir()) == []
    target = release_host.Target.create(tmp_path / "temp", IMAGE, 8000, "active")
    assert target.root == tmp_path / "temp"


def test_fresh_instance_is_private_and_credentials_never_enter_manifest(tmp_path):
    from scripts.release_host import Target

    source = Target.create(tmp_path / "a", IMAGE, 8111, "active")
    other = Target.create(tmp_path / "b", IMAGE, 8112, "recovery")
    assert source.instance != other.instance and source.project != other.project
    secrets = set()
    for t in (source, other):
        assert t == Target.load(t.root)
        assert t.root.stat().st_mode & 0o777 == 0o700
        assert t.private.stat().st_mode & 0o777 == 0o700
        for name in ("database", "reviewer", "bootstrap"):
            path = t.private / name
            assert path.stat().st_mode & 0o777 == 0o444
            secret = path.read_text().strip()
            assert len(secret) == 64 and int(secret, 16) > 0
            secrets.add(secret)
        settings = json.loads((t.root / "instance.json").read_bytes())
        assert settings["purpose"] == t.purpose
        for secret in secrets:
            assert secret not in t.env.read_text() + str(settings) + repr(t)
        assert t.project == "bc-" + t.instance
    assert len(secrets) == 6


@pytest.mark.parametrize("case", ["credential", "env", "redirect", "directory", "identical"])
def test_refuse_mixed_or_replaced_instance_settings(tmp_path, case):
    from scripts.release_files import ReleaseError
    from scripts.release_host import Target

    t = Target.create(tmp_path / "a", IMAGE, 8111, "active")
    file = t.private / "database"
    if case == "env":
        with t.env.open("ab") as stream:
            stream.write(b"COMPOSE_FILE=bad.yaml\n")
    if case == "directory":
        t.root.chmod(0o755)
    if case == "credential":
        file.chmod(0o666)
    if case == "identical":
        file.chmod(0o600)
        file.write_bytes((t.private / "reviewer").read_bytes())
        file.chmod(0o444)
    if case == "redirect":
        file.rename(t.private / "old")
        file.symlink_to(t.private / "old")
    with pytest.raises(ReleaseError):
        Target.load(t.root)


def test_docker_never_inherits_an_ambient_endpoint_or_logs_output(monkeypatch):
    from scripts.release_engine import Docker
    from scripts.release_files import ReleaseError

    calls = []
    monkeypatch.setenv("DOCKER_HOST", "tcp://example.invalid:2345")
    monkeypatch.setenv("COMPOSE_PROJECT_NAME", "unrelated")

    def invoke(args, **kwargs):
        calls.append(args)
        assert not kwargs.get("shell")
        assert kwargs["timeout"] <= 600
        assert set(kwargs["env"]) <= {"HOME", "PATH", "LC_ALL", "LANG"}
        return subprocess.CompletedProcess(args, 1, b"private", b"private")

    monkeypatch.setattr(subprocess, "run", invoke)
    with pytest.raises(ReleaseError) as failure:
        Docker(sudo=True).run("info")
    assert "private" not in str(failure.value)
    assert calls == [["sudo", "-n", "docker", "--host", "unix:///var/run/docker.sock", "info"]]


def test_container_diagnostics_check_published_host_and_artifacts(tmp_path):
    from scripts.release_files import ReleaseError
    from scripts.release_host import Target, check_container

    target = Target.create(tmp_path / "a", IMAGE, 8111, "active")
    expected = {
        "image": IMAGE,
        "project": target.project,
        "service": "api",
        "status": "healthy",
        "user": "10001:10001",
        "read_only": True,
        "volumes": [target.project + "_artifacts"],
        "networks": [target.project + "_default", target.project + "_loopback"],
        "published": {"8000/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8111"}]},
    }
    check_container(target, "api", expected)
    for field, invalid in [
        ("project", "other"),
        ("user", "root"),
        ("status", "unhealthy"),
        ("published", {"8000/tcp": None}),
        ("volumes", ["elsewhere"]),
        ("image", "sha256:" + "a" * 64),
        ("networks", []),
        ("read_only", False),
        ("published", {"8000/tcp": [{"HostIp": "0.0.0.0", "HostPort": "8111"}]}),
    ]:
        with pytest.raises(ReleaseError):
            check_container(target, "api", {**expected, field: invalid})
    worker = {
        **expected,
        "service": "worker",
        "published": {},
        "networks": [target.project + "_default"],
    }
    check_container(target, "worker", worker)
    with pytest.raises(ReleaseError):
        check_container(target, "worker", expected)


def test_operator_file_writes_are_exclusive(tmp_path):
    from scripts.release_files import write_json

    path = tmp_path / "known.json"
    write_json(path, {"a": "b"})
    with pytest.raises(FileExistsError):
        write_json(path, {"a": "c"})
    assert path.stat().st_mode & 0o777 == 0o600
    assert json.loads(path.read_bytes()) == {"a": "b"}


def test_only_the_generated_credentials_retire_after_disposable_teardown(monkeypatch, tmp_path):
    from scripts import rehearsal
    from scripts.release_files import ReleaseError
    from scripts.release_host import Target

    target = Target.create(tmp_path / "new", IMAGE, 8014, "active")
    prior = target.root / "other"
    prior.write_text("keep")
    checks = []
    names = ("database", "bootstrap", "reviewer")
    marker = (target.private / names[0]).read_text().strip()
    with pytest.raises(ReleaseError, match="Private credential") as exc:
        rehearsal.credentials([target], {"nested": [marker]})
    assert marker not in str(exc.value)
    assert rehearsal.credentials([target], {}) == {"credentials_found": 0, "credentials_checked": 3}

    def record(*args, **options):
        checks.append(args[2:4])

    def incomplete(*args, **options):
        raise ReleaseError("Still active")

    monkeypatch.setattr(Target, "compose", record)
    monkeypatch.setattr(rehearsal, "ensure_unused", incomplete)
    with pytest.raises(ReleaseError, match="Still active"):
        rehearsal.discard(None, target)
    assert all((target.private / name).exists() for name in names)
    monkeypatch.setattr(rehearsal, "ensure_unused", lambda *_args, **_opts: None)
    rehearsal.discard(None, target)
    assert checks == [("down", "--volumes")] * 2
    assert not any((target.private / name).exists() for name in names)
    assert prior.read_text() == "keep"


def test_rehearsal_keeps_replaced_files_after_stopping(monkeypatch, tmp_path):
    from scripts import rehearsal
    from scripts.release_files import ReleaseError
    from scripts.release_host import Target

    target = Target.create(tmp_path / "new", IMAGE, 8017, "active")
    monkeypatch.setattr(Target, "compose", lambda *_args, **_opts: None)
    path = target.private / "database"

    def changed(*_args, **_opts):
        path.rename(target.private / "old")
        path.write_text("0123456789abcdef" * 4 + "\n")
        path.chmod(0o444)

    monkeypatch.setattr(rehearsal, "ensure_unused", changed)
    with pytest.raises(ReleaseError, match="changed"):
        rehearsal.discard(None, target)
    assert path.exists() and (target.private / "reviewer").exists()

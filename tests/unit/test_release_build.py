"""Only the installed application, pinned service tools and selected Linux wheels."""

import hashlib
import os
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_build_uses_exact_locked_amd64_runtime_wheels():
    from scripts.release_wheels import planned

    wheels = planned(ROOT)
    assert len(wheels) == 32
    assert all(not name.startswith(("pytest", "playwright", "ruff")) for name in wheels)
    assert all(url.endswith("/" + name) for name, (url, _) in wheels.items())
    assert any(name.startswith("psycopg_binary-") and "x86_64" in name for name in wheels)


@pytest.mark.parametrize("wrong", ["missing", "extra", "bytes", "link", "nested"])
def test_wheelhouse_is_a_closed_inventory(tmp_path, wrong):
    from scripts.release_wheels import verify

    path = tmp_path / "example.whl"
    path.write_bytes(b"synthetic")
    expected = {path.name: ("https://example.invalid/", sha(path))}
    verify(tmp_path, expected)
    if wrong == "missing":
        path.unlink()
    elif wrong == "bytes":
        path.write_bytes(b"different")
    elif wrong == "extra":
        (tmp_path / ".env").touch()
    elif wrong == "nested":
        (tmp_path / "data").mkdir()
    else:
        path.rename(tmp_path / "other")
        path.symlink_to("other")
        expected["other"] = expected[path.name]
    with pytest.raises(ValueError):
        verify(tmp_path, expected)


def test_software_inventory_identifies_installed_assets():
    from busconfig.operations.image import software

    data = software()
    assert data["version"] == "0.1.1"
    assert data["python"] == ".".join(map(str, sys.version_info[:3]))
    package = ROOT / "src/busconfig"
    migrations = package / "persistence/migrations"
    assert data["schema"] == {p.name: sha(p) for p in migrations.glob("*.sql")}
    assert len(data["schema"]) == 6
    assert data["prompts"] == {p.stem + "-v2": sha(p) for p in (package / "prompts").glob("*.txt")}
    assert len(data["prompts"]) == 3
    assert data["workflow"] == "workflow-v5"
    assert data["export"] == "workbook-v5"
    assert data["model"]["server"] == "b13170-b03a763b5"
    assert data["model"]["weights"].startswith("sha256:74a4")
    assert data["uid"] == os.geteuid()


def test_no_runtime_service_can_build_or_pull_implicitly():
    folder = ROOT / "deploy"
    compose = yaml.safe_load((folder / "compose.yaml").read_bytes())
    for name, service in compose["services"].items():
        assert "build" not in service and service["pull_policy"] == "never"
        if name != "db":
            assert service["image"].startswith("$" + "{APP_IMAGE:?")
            assert service["read_only"] and service["user"] == "10001:10001"
            assert service["cap_drop"] == ["ALL"]
            assert "BUSCONFIG_DATABASE_URL" not in service["environment"]
        if name != "api":
            assert not service.get("ports")
    assert compose["services"]["api"]["ports"][0].startswith("127.0.0.1:")
    assert compose["networks"]["default"]["internal"] is True
    assert set(compose["services"]["api"]["networks"]) == {"default", "loopback"}
    for name, service in compose["services"].items():
        if name != "api":
            assert "loopback" not in service.get("networks", [])
    edge = compose["networks"]["loopback"]
    assert edge["driver_opts"]["com.docker.network.bridge.host_binding_ipv4"] == "127.0.0.1"
    assert not compose["services"]["worker"].get("ports")
    assert "migrate" in compose["services"]
    assert "healthcheck" in compose["services"]["db"]
    assert "healthcheck" in compose["services"]["worker"]
    assert "healthcheck" in compose["services"]["api"]
    assert not any("volumes_from" in c for c in compose["services"].values())


def test_build_installs_the_wheel_and_fixes_runtime_timestamps():
    dockerfile = (ROOT / "deploy/Dockerfile").read_text()
    plan = yaml.safe_load((ROOT / "deploy/build.yaml").read_bytes())["services"]["build"]
    assert plan["build"]["network"] == "none"
    assert plan["build"]["args"]["SOURCE_DATE_EPOCH"] == "1704067200"
    assert "--no-install-project" in dockerfile
    assert "uv build --offline --no-index --wheel" in dockerfile
    assert "install --no-cache-dir --no-index --no-deps" in dockerfile
    assert "find /out -exec touch -h" in dockerfile
    assert "COPY --from=build /out/ /" in dockerfile
    assert "uv_cache.json" not in dockerfile


def test_build_uses_the_immutable_toolchain_without_network():
    from scripts.release_wheels import pins

    dockerfile = (ROOT / "deploy/Dockerfile").read_text()
    assert len(pins(ROOT)) == 3
    assert all("@sha256:" in image for image in pins(ROOT).values())
    assert all(
        "RUN --network=none" in row for row in dockerfile.splitlines() if row.startswith("RUN ")
    )
    assert "uv sync --offline --frozen --no-dev --no-editable --no-index" in dockerfile
    assert dockerfile.count("python -m pip --isolated --disable-pip-version-check") == 2
    assert "--only-binary=:all: --find-links /packages --require-hashes -r deps.txt" in dockerfile
    assert "uv export --frozen --no-dev --no-emit-project" in dockerfile
    assert dockerfile.count("--no-compile") == 2
    assert "uv pip check" in dockerfile
    assert "USER 10001:10001" in dockerfile
    assert (ROOT / ".dockerignore").read_text().splitlines()[0] == "**"

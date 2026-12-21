"""Exercise the launch and stop barriers without touching a real Docker socket."""

import json
from types import SimpleNamespace

import pytest

from scripts import release
from scripts.release_files import ReleaseError
from scripts.release_host import Target

IMAGE = "sha256:" + "b" * 64
IDS = {"api": "a" * 64, "worker": "b" * 64, "db": "c" * 64}


@pytest.mark.parametrize(
    "api,worker", [("http", "disabled"), ("disabled", "http"), ("http", "http"), ("", "disabled")]
)
def test_ordinary_smoke_refuses_model_access_before_writing(tmp_path, api, worker):
    output = tmp_path / "new"
    modes = {"api": api, "worker": worker}
    seen = []

    def compose(engine, *args, **kwargs):
        if args[:2] == ("ps", "-q"):
            return IDS[args[2]]
        assert args[:2] == ("exec", "-T") and "load_settings" in args[-1]
        seen.append(args[2])
        return modes[args[2]]

    def run(*args, **kwargs):
        pytest.fail("A client ran before both profiles were verified")

    t = SimpleNamespace(compose=compose, private=tmp_path, image=IMAGE)
    with pytest.raises(ReleaseError, match="model-disabled"):
        release.smoke(SimpleNamespace(run=run), t, output)
    assert any(modes[s] != "disabled" for s in seen)
    assert not output.exists()


@pytest.mark.parametrize("reprint", [False, True])
def test_profiles_are_only_required_for_an_ordinary_demo(tmp_path, reprint):
    output = tmp_path / "new"
    previous = tmp_path / "previous.json"
    previous.write_bytes(b"{}")
    seen = []

    def compose(engine, *args, **kwargs):
        if args[:2] == ("ps", "-q"):
            return IDS["api"]
        assert args[:2] == ("exec", "-T")
        seen.append(args[2])
        return "disabled"

    def run(*args, **kwargs):
        assert ("--reproduce" in args) == reprint
        report = dict(
            mode="reproduce" if reprint else "demo",
            revision_id="R",
            file_hash="sha256:" + release.digest(b"unchanged"),
            manifest_hash="sealed",
        )
        (output / "report.json").write_text(json.dumps(report))
        (output / "approved.xlsx").write_bytes(b"unchanged")

    t = SimpleNamespace(compose=compose, private=tmp_path, image=IMAGE)
    result = release.smoke(SimpleNamespace(run=run), t, output, previous if reprint else None)
    assert seen == ([] if reprint else ["api", "worker"])
    assert result["mode"] == ("reproduce" if reprint else "demo")


@pytest.mark.parametrize(
    "service,status",
    [
        ("api", "exited 137 false"),
        ("worker", "exited 137 false"),
        ("worker", "exited 3 false"),
        ("worker", "exited 0 true"),
        ("db", "exited 1 false"),
        ("worker", "restarting 0 false"),
    ],
)
def test_stop_cannot_report_success_for_a_disappeared_task(service, status):
    stopped = set()

    def compose(engine, *args, **kwargs):
        name = args[-1]
        if args[0] == "stop":
            stopped.add(name)
        else:
            assert args[0] == "ps"
            return "" if name in stopped else IDS[name]

    def run(*args, **kwargs):
        assert args[0] == "inspect"
        return status if args[-1] == IDS[service] else "exited 0 false"

    with pytest.raises(ReleaseError, match="graceful"):
        release.stop(SimpleNamespace(run=run), SimpleNamespace(compose=compose))
    order = ["api", "worker", "db"]
    assert stopped == set(order[: order.index(service) + 1])


@pytest.mark.parametrize("active", [set(IDS), {"worker"}, set()])
def test_stop_allows_a_late_reply_and_handles_an_incomplete_site(active):
    stopped = []
    checked = []

    def compose(engine, *args, **kwargs):
        name = args[-1]
        if args[0] == "ps":
            return IDS[name] if name in active and name not in stopped else ""
        assert args[:2] == ("stop", "-t") and int(args[2]) >= 60
        stopped.append(name)

    def run(*args, **kwargs):
        assert args[0] == "inspect"
        checked.append(args[-1])
        return "exited 0 false"

    release.stop(SimpleNamespace(run=run), SimpleNamespace(compose=compose))
    assert stopped == [name for name in IDS if name in active]
    assert checked == [IDS[name] for name in stopped]


@pytest.mark.parametrize(
    "resource, outsider",
    [
        ("label=com.docker.compose.project=", "running True"),
        ("label=com.docker.compose.project=", "created True"),
        ("network=", "paused False"),
        ("volume=postgres", "running False"),
        ("volume=artifacts", "running False"),
        ("volume=artifacts", "restarting False"),
    ],
)
def test_admission_waits_for_maintenance_and_foreign_mounts(
    tmp_path, monkeypatch, resource, outsider
):
    target = Target.create(tmp_path / "new", IMAGE, 8014, "active")
    release.write_json(target.root / "ready.json", release.identity(target))

    def compose(self, engine, *args, **kwargs):
        assert args[0] == "ps", "No service may start until the installation is clear"
        return IDS["db"] if args[-1] == "db" else ""

    def run(*args, **kwargs):
        if args[:2] == ("volume", "inspect"):
            return target.project
        assert args[:2] == ("container", "ls")
        label = args[args.index("--filter") + 1]
        key = label.replace(target.project + "_", "")
        if key.startswith(resource):
            return "f" * 64 + " " + outsider
        return "" if key == "volume=artifacts" else IDS["db"] + " running False"

    monkeypatch.setattr(Target, "compose", compose)
    with pytest.raises(ReleaseError, match="maintenance"):
        release.up(SimpleNamespace(run=run), target, {})

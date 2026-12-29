"""Fictional records exercise rejection paths. No client measurements are asserted here."""

import json

import pytest

from desktop.tests.acceptance import MANUAL, METRICS, assemble, distribution, pin


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8-sig")
    return pin(path)


def bundle(folder):
    lines = [
        f"{pin(p)}  {p.relative_to(folder).as_posix()}\n"
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    ]
    output = folder / "SHA256SUMS"
    output.write_text("".join(lines), encoding="utf-8")
    return pin(output)


@pytest.fixture
def records(tmp_path):
    candidate, kit, win10, win11 = (tmp_path / name for name in ("candidate", "kit", "10", "11"))
    build = write(
        candidate / "BUILD.json",
        {
            "format": 1,
            "webview2": "embedded",
            "target": "x86_64-pc-windows-msvc",
            "version": "0.0.0",
        },
    )
    setup = write(candidate / f"BusConfig-0.0.0-x64-{build[:12]}-offline.exe", "test only")
    sample = write(kit / "sample/manifest.json", "synthetic")
    machine = dict(
        manifest=build,
        installer=setup,
        candidate=bundle(candidate),
        kit=bundle(kit),
        status="passed",
        stage="complete",
        x64=True,
        cpu="Synthetic x64",
        client=True,
        webviewBefore="absent",
        webviewAfter="1.0.0.0",
        cores=4,
        memoryKiB=4096,
        installMs=42,
        requested=2,
    )
    for folder, version in ((win10, "10.0.19045"), (win11, "10.0.26100")):
        write(
            folder / "machine.json", machine | {"version": version, "os": "Windows " + folder.name}
        )
        write(
            folder / "host.json",
            [{"round": i, "hostPeakAtReady": 42, "readyMs": 100} for i in [1, 2]],
        )
        write(
            folder / "runs/metrics.json",
            dict(
                kit_sha256=machine["kit"],
                prism_sha256=sample,
                platform="win32",
                python="3.12.14",
                completed=2,
                requested=2,
                status="passed",
                stage="complete",
                distributions={
                    key: distribution([1, 3] * (10 if key == "pipe_health_ms" else 1))
                    for key in METRICS
                },
            ),
        )
        notes = write(folder / "notes.txt", "synthetic manual check")
        write(folder / "manual.json", dict.fromkeys(MANUAL, True) | {"notes_sha256": notes})
    return candidate, kit, win10, win11


def test_paired_record_excludes_unstructured_notes(records):
    result = assemble(*records)
    assert result["manifest"] == pin(records[0] / "BUILD.json")
    assert [r["system"] for r in result["clients"]] == ["win10", "win11"]
    assert result["clients"][1]["worker"]["pipe_health_ms"]["n"] == 20
    assert "synthetic manual check" not in json.dumps(result)


@pytest.mark.parametrize(
    "file,field,value",
    [
        ("machine.json", "client", False),
        ("machine.json", "x64", False),
        ("machine.json", "os", "Windows Server 2025"),
        ("machine.json", "webviewAfter", "0.0.0.0"),
        ("machine.json", "cores", 0),
        ("machine.json", "cpu", " "),
        ("machine.json", "version", "10.0.26100.invalid"),
        ("machine.json", "version", "10.0.19045"),
        ("machine.json", "manifest", "changed"),
        ("machine.json", "installer", "changed"),
        ("machine.json", "kit", "changed"),
        ("machine.json", "webviewBefore", "1.0.0.0"),
        ("machine.json", "status", "incomplete"),
        ("runs/metrics.json", "completed", 1),
        ("runs/metrics.json", "distributions", {}),
        ("runs/metrics.json", "platform", "linux"),
        ("manual.json", "keyboard_150_percent", None),
        ("manual.json", "notes_sha256", "unverified"),
    ],
)
def test_unverified_client_cannot_pass(records, file, field, value):
    path = records[3] / file
    write(path, json.loads(path.read_bytes()) | {field: value})
    with pytest.raises(ValueError):
        assemble(*records)


def test_rejects_forged_median_and_modified_bundles(records):
    path = records[2] / "runs/metrics.json"
    original = json.loads(path.read_bytes())
    data = json.loads(path.read_bytes())
    data["distributions"]["selection_ms"]["p50"] += 1
    write(path, data)
    with pytest.raises(ValueError, match="distribution"):
        assemble(*records)
    write(path, original)
    write(records[1] / "unexpected", "external")
    with pytest.raises(ValueError, match="inventory"):
        assemble(*records)

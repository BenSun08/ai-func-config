"""Synthetic packaging checks. No external downloads, desktop install or live projects."""

import ast
import json
import stat
import struct
import subprocess
import sys
import sysconfig
import zipfile
from pathlib import Path

import pytest

from desktop.installer import build, payload, verify


def test_input_set_is_pinned_and_closed_over_worker_imports():
    pins = payload.pins(False)
    assert len(payload.WHEELS) == 10
    assert set(pins) - set(payload.pins(True)) == {"webview2", "nsis"}
    assert all(
        p["url"].startswith("https://") and len(bytes.fromhex(p["sha"])) == 32
        for p in pins.values()
    )
    assert all(
        pins[n]["name"].endswith(("-none-any.whl", "-cp312-cp312-win_amd64.whl"))
        for n in payload.WHEELS
    )
    assert {p.name for p in payload.UI.iterdir()} == payload.ASSETS
    files = payload.worker_files()
    known = {
        ".".join(p.relative_to("src").with_suffix("").parts).removesuffix(".__init__")
        for p in files
    }
    assert len(known) == len(files)
    assert not known.intersection({"busconfig.ui", "busconfig.workflow", "busconfig.settings"})
    for path in files:
        for node in ast.walk(ast.parse((payload.ROOT / path).read_bytes())):
            if isinstance(node, ast.ImportFrom):
                modules = [node.module]
                # "from package import module" also names a source file.
                if node.module and node.module.startswith("busconfig."):
                    package_dir = payload.ROOT / "src" / Path(*node.module.split("."))
                    modules.extend(
                        f"{node.module}.{name.name}"
                        for name in node.names
                        if (package_dir / f"{name.name}.py").is_file()
                    )
            elif isinstance(node, ast.Import):
                modules = [n.name for n in node.names]
            else:
                continue
            for module in modules:
                package = module.split(".")[0]
                if package == "busconfig":
                    assert module in known
                else:
                    assert package in sys.stdlib_module_names or package in {
                        "pydantic",
                        "pydantic_core",
                        "docx",
                        "lxml",
                        "openpyxl",
                        "yaml",
                    }


def test_worker_starts_from_packaged_sources(tmp_path, monkeypatch):
    for file in payload.worker_files():
        payload.write(tmp_path / file.relative_to("src"), (payload.ROOT / file).read_bytes())
    # Keep installed wheels available without loading the editable checkout's .pth file.
    monkeypatch.delenv("BUSCONFIG_WORKSTATION_HOME", raising=False)
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            "-S",
            "-c",
            "import runpy, sys\nsys.path[:0] = sys.argv[1:]\n"
            "runpy.run_module('busconfig.desktop', run_name='__main__')",
            tmp_path,
            sysconfig.get_path("purelib"),
            sysconfig.get_path("platlib"),
        ],
        cwd=tmp_path,
        stdin=subprocess.DEVNULL,
        check=True,
        timeout=45,
    )


def test_runtime_omits_ambient_package_sources_and_unrelated_binaries():
    for name in (
        "Lib/test/data.py",
        "Lib/site-packages/x.py",
        "Lib/ensurepip/a.py",
        "DLLs/_testconsole.pyd",
        "DLLs/_tkinter.pyd",
        "pythonw.exe",
    ):
        assert not payload.python_file(Path(name))
    for name in ("python312.dll", "DLLs/_sqlite3.pyd", "Lib/sqlite3/__init__.py"):
        assert payload.python_file(Path(name))


@pytest.mark.parametrize("part", ["../x", "/x", "C:/x", "lib/a:b", "a\\b", "CON.txt", "a./b"])
def test_unsafe_archive_members_refused(part):
    with pytest.raises(ValueError):
        payload.member(part)


def test_archive_rejects_links_and_install_hooks(tmp_path):
    link = zipfile.ZipInfo("a")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    for index, name in enumerate((link, "auto.pth", "install.exe", "app.data/bin/tool")):
        path = tmp_path / f"{index}.whl"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(name, b"synthetic")
        with pytest.raises(ValueError):
            payload.unpack(path, tmp_path / "site", wheel=True)
        assert not (tmp_path / "site").exists()


def test_no_unpinned_fallback_for_bad_or_missing_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(payload.urllib.request, "urlopen", lambda *_: pytest.fail("network"))
    row = payload.pins(False)["webview2"]
    for offline in (True, False):
        with pytest.raises(ValueError, match="pinned input"):
            payload.fetch(row, tmp_path, offline)
        (tmp_path / row["name"]).write_bytes(b"wrong")


def test_file_inventory_detects_missing_changed_and_additional_content(tmp_path):
    worker = tmp_path / "worker.py"
    worker.write_bytes(b"synthetic")
    manifest = tmp_path / "BUILD.json"
    manifest.write_text(json.dumps({"format": 1, "files": verify.hashes(tmp_path)}))
    pin = verify.sha(manifest)
    assert verify.verify(tmp_path, pin)["files"]["worker.py"] == verify.sha(worker)
    with pytest.raises(ValueError, match="manifest"):
        verify.verify(tmp_path, "a" * 64)
    worker.write_bytes(b"changed")
    with pytest.raises(ValueError, match="file mismatch"):
        verify.verify(tmp_path, pin)
    worker.unlink()
    with pytest.raises(ValueError, match="file mismatch"):
        verify.verify(tmp_path, pin)
    worker.write_bytes(b"synthetic")
    (tmp_path / "extra.txt").write_bytes(b"unlisted")
    with pytest.raises(ValueError, match="file mismatch"):
        verify.verify(tmp_path, pin)


def test_cross_build_requires_matching_x64_loader_before_archive(tmp_path):
    data = bytearray(256)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 128)
    data[128:134] = b"PE\0\0\x64\x86"
    (tmp_path / build.APP).write_bytes(data)
    original = tmp_path / "x64" / "WebView2Loader.dll"
    original.parent.mkdir()
    original.write_bytes(data)
    catalog = [{"name": "webview2-com-sys", "manifest_path": str(tmp_path / "Cargo.toml")}]
    with pytest.raises(ValueError, match="loader"):
        build.native_files(tmp_path, catalog, tmp_path / "missing", build.GNU)
    (tmp_path / original.name).write_bytes(data)
    output = tmp_path / "matched"
    build.native_files(tmp_path, catalog, output, build.GNU)
    assert {p.name for p in output.iterdir()} == {build.APP, original.name}
    data[132:134] = b"\x4c\x01"
    (tmp_path / build.APP).write_bytes(data)
    with pytest.raises(ValueError, match="x64"):
        build.x64(tmp_path / build.APP)


def test_no_installer_downgrade_or_overwrite(tmp_path):
    cache = tmp_path / "cache"
    with pytest.raises(ValueError, match="fresh"):
        build.candidate(cache, tmp_path, build.MSVC, True, True)
    with pytest.raises(ValueError, match="Windows"):
        build.candidate(cache, tmp_path / "out", build.GNU, False, True)
    assert not cache.exists()


def test_separate_webview_needs_the_exact_offline_resource(tmp_path):
    exe = tmp_path / "MicrosoftEdgeWebView2RuntimeInstallerX64.exe"
    exe.write_bytes(b"synthetic")
    info = {"inputs": {"webview2": {"sha": verify.sha(exe)}}}
    verify.verify_webview(exe, info)
    exe.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Unexpected offline"):
        verify.verify_webview(exe, info)
    with pytest.raises(ValueError, match="Unexpected offline"):
        verify.verify_webview(tmp_path / "absent", info)


def test_msvc_loader_can_find_both_private_runtime_files_beside_the_host(tmp_path):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    data = bytearray(256)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 128)
    data[128:134] = b"PE\0\0\x64\x86"
    names = ["vcruntime140.dll", "vcruntime140_1.dll"]
    for i, name in enumerate(names):
        data[-1] = i
        (runtime / name).write_bytes(data)
    build.host_runtime(tmp_path)
    for name in names:
        assert verify.sha(tmp_path / name) == verify.sha(runtime / name)


def test_windows_verification_does_not_inherit_an_incompatible_core_module_path(
    tmp_path, monkeypatch
):
    from types import SimpleNamespace

    exe = tmp_path / "WebView2.exe"
    env = {"PSModulePath": "incompatible", "SystemRoot": str(tmp_path)}
    monkeypatch.setattr(build, "os", SimpleNamespace(name="nt", environ=env))
    commands = []
    monkeypatch.setattr(
        build.subprocess, "run", lambda args, **kwargs: commands.append((args, kwargs))
    )
    build.check_publisher(exe)
    [(args, kwargs)] = commands
    assert not any(k.upper() == "PSMODULEPATH" for k in kwargs["env"])
    assert kwargs["env"]["BUSCONFIG_SIGNED_WEBVIEW"] == str(exe) and kwargs["check"]
    assert "$PSHOME" in args[-1] and "Microsoft.PowerShell.Security" in args[-1]
    assert "Get-AuthenticodeSignature" in args[-1] and "Microsoft Corporation" in args[-1]

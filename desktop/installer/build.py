"""Build an unpublished, side-by-side Windows x64 desktop candidate."""

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tomllib
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from desktop.installer.payload import (
    HERE,
    HOST,
    ROOT,
    assemble,
    check_sources,
    fetch,
    pins,
    unpack,
    write,
)
from desktop.installer.verify import hashes, sha, verify

MSVC = "x86_64-pc-windows-msvc"
GNU = "x86_64-pc-windows-gnu"
APP = "busconfig-desktop.exe"


def run(*args, cwd=HOST):
    return subprocess.check_output(args, cwd=cwd, encoding="utf-8").strip()


def metadata(path):
    return tomllib.loads(path.read_text(encoding="utf-8"))


def build_host(target, offline):
    rust = run("rustc", "--version")
    if rust.split()[1] != metadata(HOST / "rust-toolchain.toml")["toolchain"]["channel"]:
        raise ValueError("Wrong compiler")
    common = ["--locked"] + (["--offline"] if offline else [])
    run("cargo", "build", *common, "--release", "--target", target, "--jobs", "2")
    catalog = json.loads(
        run("cargo", "metadata", *common, "--format-version", "1", "--filter-platform", target)
    )
    release = Path(catalog["target_directory"]) / target / "release"
    return release, catalog["packages"], rust


def x64(exe):
    data = exe.read_bytes()
    if len(data) < 64 or data[:2] != b"MZ":
        raise ValueError("Not a PE image")
    offset = struct.unpack_from("<I", data, 60)[0]
    if data[offset : offset + 6] != b"PE\0\0\x64\x86":
        raise ValueError("Expected Windows x64")
    return data


def native_files(release, catalog, root, target):
    data = x64(release / APP)
    write(root / APP, data)
    if target == GNU or b"webview2loader.dll\0" in data.lower():
        (package,) = (p for p in catalog if p["name"] == "webview2-com-sys")
        original = Path(package["manifest_path"]).parent / "x64/WebView2Loader.dll"
        built = release / original.name
        if not built.is_file() or sha(original) != sha(built):
            raise ValueError("Unverified WebView2 loader")
        write(root / original.name, x64(built))


def host_runtime(root):
    # The Windows loader searches beside the host executable before Python is
    # started. The private interpreter's subdirectory is not on that path.
    for name in ("vcruntime140.dll", "vcruntime140_1.dll"):
        write(root / name, x64(root / "runtime" / name))


def notices(catalog, files, root):
    lock = {
        (p["name"], p["version"]): p["checksum"]
        for p in metadata(HOST / "Cargo.lock")["package"]
        if "checksum" in p
    }
    (css,) = (p for p in catalog if p["name"] == "cssparser")
    result = []
    for pkg in sorted(catalog, key=lambda p: (p["name"], p["version"])):
        key = (pkg["name"], pkg["version"])
        if key[0] == "busconfig-desktop":
            continue
        base = Path(pkg["manifest_path"]).parent
        docs = sorted(
            p
            for p in base.iterdir()
            if p.is_file()
            and p.name.lower().startswith(("license", "licence", "copyright", "notice", "copying"))
        )
        if not docs:
            if key[0].startswith("webview2-com"):
                docs = [files["webview2-rs-LICENSE.txt"]]
            elif key[0] == "alloc-stdlib":
                docs = [files["rust-alloc-no-stdlib-LICENSE.txt"]]
            elif key[0] == "selectors" and pkg["license"] == css["license"] == "MPL-2.0":
                docs = [Path(css["manifest_path"]).parent / "LICENSE"]
            else:
                raise ValueError("No license file for " + key[0])
        refs = []
        for doc in docs:
            path = Path("licenses") / "-".join(key) / doc.name
            write(root / path, doc.read_bytes())
            refs.append(path.as_posix())
        result.append(
            {
                "crate": key[0],
                "version": key[1],
                "sha": lock[key],
                "license": pkg["license"],
                "source": f"https://crates.io/api/v1/crates/{key[0]}/{key[1]}/download",
                "notices": refs,
            }
        )
    return result


def check_publisher(binary):
    # This runs on the connected build host before staging the offline installer.
    if os.name != "nt":
        raise ValueError("Validate the WebView2 publisher on a Windows build machine")
    # pwsh can export its own incompatible modules through Python to
    # Windows PowerShell. Use the system engine and its matching module.
    system = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    cmd = r"""
    $ErrorActionPreference = 'Stop'
    Import-Module "$PSHOME\Modules\Microsoft.PowerShell.Security\Microsoft.PowerShell.Security.psd1"
    $sig = Get-AuthenticodeSignature -LiteralPath $env:BUSCONFIG_SIGNED_WEBVIEW
    if ($sig.Status -ne 'Valid' -or
        $sig.SignerCertificate.GetNameInfo('SimpleName',$false) -ne 'Microsoft Corporation') {
        throw 'Invalid WebView2 signature or publisher'
    }
    """
    subprocess.run(
        [system, "-NonInteractive", "-NoProfile", "-Command", cmd],
        env=env | {"BUSCONFIG_SIGNED_WEBVIEW": str(binary)},
        check=True,
    )


def compressed(root, name, out):
    with zipfile.ZipFile(out, "x") as archive:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                dest = name + "/" + path.relative_to(root).as_posix()
                info = zipfile.ZipInfo(dest)
                info.create_system = 0
                info.external_attr = 32
                archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(out) as archive:
        if archive.testzip() is not None:
            raise ValueError("Damaged portable ZIP")


def install_exe(stage, files, name, pin, separate):
    env = os.environ.copy()
    if os.name == "nt":
        unpack(files["nsis"], stage / "tools")
        (compiler,) = (stage / "tools").glob("nsis-*/makensis.exe")
        prefix = "/"
    else:
        # Cross builds are a distinct package. Use the locked Debian NSIS stubs.
        for key in ("nsis", "nsis-common"):
            subprocess.run(["dpkg-deb", "-x", files[key], stage / "tools"], check=True)
        compiler = stage / "tools/usr/bin/makensis"
        env["NSISDIR"] = str(stage / "tools/usr/share/nsis")
        prefix = "-"
    flags = ["V2", "INPUTCHARSET", "DBUILD_ID=" + name, "DMANIFEST=" + pin]
    if separate:
        flags.append("DSEPARATE_WEBVIEW")
    else:
        shutil.copyfile(files["webview2"], stage / "WebView2.exe")
        if sha(stage / "WebView2.exe") != sha(files["webview2"]):
            raise ValueError("WebView2 changed during staging")
        check_publisher(stage / "WebView2.exe")
    shutil.copyfile(HERE / "installer.nsi", stage / "installer.nsi")
    args = [prefix + flag for flag in flags]
    args.insert(2, "UTF8")
    subprocess.run([compiler, *args, "installer.nsi"], cwd=stage, check=True, env=env)
    return stage / "BusConfigOffline.exe"


def candidate(cache, output, target, portable, offline, separate=False):
    cache, output = cache.resolve(), output.resolve()
    if output.exists() or output.is_relative_to(ROOT) or cache.is_relative_to(ROOT):
        raise ValueError("Use an external cache and a fresh output outside the repository")
    if not portable and not separate and (os.name != "nt" or target != MSVC):
        raise ValueError("The offline installer needs a Windows x64 MSVC builder")
    check_sources()
    run("git", "diff", "HEAD", "--quiet", "--", "desktop", "src", "uv.lock", cwd=ROOT)
    version = metadata(HOST / "Cargo.toml")["package"]["version"]
    if version != json.loads((HOST / "tauri.conf.json").read_bytes())["version"]:
        raise ValueError("Inconsistent application version")
    cache.mkdir(exist_ok=True, parents=True)
    rows = pins(portable)
    if separate and os.name != "nt":
        rows.update(json.loads((HERE / "cross-inputs.json").read_bytes()))
    files = {
        name: fetch(row, cache, offline)
        for name, row in rows.items()
        if not (separate and name == "webview2")
    }
    release, catalog, rust = build_host(target, offline)
    output.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=output.parent) as folder:
        stage = Path(folder)
        root = stage / "app"
        results = stage / "results"
        results.mkdir()
        native_files(release, catalog, root, target)
        assemble(files, rows, root)
        if target == MSVC:
            host_runtime(root)
        libs = notices(catalog, files, root)
        write(root / "CRATES.json", json.dumps(libs, indent=2).encode())
        record = {
            "format": 1,
            "version": version,
            "target": target,
            "rust": rust,
            "checkout": run("git", "rev-parse", "HEAD", cwd=ROOT),
            "target_os": ["Windows 10 x64 22H2", "Windows 11 x64 24H2 or later"],
            "webview2": ("preinstalled" if portable else "adjacent" if separate else "embedded"),
            "installer_script": sha(HERE / "installer.nsi"),
            "inputs": rows,
            "locks": {"uv.lock": sha(ROOT / "uv.lock"), "Cargo.lock": sha(HOST / "Cargo.lock")},
            "files": hashes(root),
        }
        manifest = root / "BUILD.json"
        write(manifest, json.dumps(record, sort_keys=True, indent=2).encode())
        pin = sha(manifest)
        verify(root, pin)
        name = f"BusConfig-{version}-x64-{pin[:12]}"
        if os.name == "nt":
            subprocess.run(
                [root / "runtime/python.exe", "-I", "-B", root / "verify.py", pin],
                cwd=root,
                check=True,
                timeout=60,
            )
        compressed(root, name, results / (name + "-portable.zip"))
        shutil.copyfile(manifest, results / "BUILD.json")
        if not portable:
            setup = install_exe(stage, files, name, pin, separate)
            suffix = "-separate-webview.exe" if separate else "-offline.exe"
            setup.rename(results / (name + suffix))
        checks = "".join(f"{sha(p)}  {p.name}\n" for p in sorted(results.iterdir()))
        write(results / "SHA256SUMS", checks.encode())
        print(checks, end="")
        print("Checksums file", hashlib.sha256(checks.encode()).hexdigest())
        if output.exists():
            raise FileExistsError("Output was created by another build")
        results.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--target", choices=[MSVC, GNU], default=MSVC)
    layout = parser.add_mutually_exclusive_group()
    layout.add_argument(
        "--separate-webview",
        dest="separate",
        action="store_true",
        help="Use the pinned adjacent WebView2 installer if needed",
    )
    layout.add_argument("--portable", action="store_true", help="Require preinstalled WebView2")
    parser.add_argument("--offline", action="store_true", help="Use verified cached inputs only")
    candidate(**vars(parser.parse_args()))

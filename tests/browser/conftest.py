"""Use an isolated Chromium profile with no persistent browser state."""

import os
from pathlib import Path
from shutil import which

import pytest
from playwright.sync_api import expect


@pytest.fixture(scope="session")
def browser_type_launch_args():
    binary = (
        os.environ.get("BUSCONFIG_CHROMIUM_PATH") or which("chromium") or which("google-chrome")
    )
    mac = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if not binary and mac.is_file():
        binary = str(mac)
    opts = {
        "headless": True,
        "args": [
            "--disable-background-networking",
            "--disable-component-update",
            "--disable-sync",
            "--no-first-run",
            "--disable-default-apps",
        ],
    }
    if binary:
        opts["executable_path"] = binary
    return opts


@pytest.fixture(scope="session")
def browser_context_args():
    return {
        "locale": "zh-CN",
        "reduced_motion": "reduce",
        "viewport": {"width": 1440, "height": 980},
        "service_workers": "block",
    }


@pytest.fixture
def tab(page, site):
    expect.set_options(timeout=20000)
    page.set_default_timeout(20000)
    page.set_default_navigation_timeout(30000)
    errors = []
    external = []

    def inspect(p):
        p.on("pageerror", lambda err: errors.append(str(err)[:100]))
        p.on(
            "request",
            lambda req: (
                external.append(req.url.split("/")[2])
                if not req.url.startswith(site.url + "/")
                and req.url.startswith(("http:", "https:"))
                else None
            ),
        )
        p.on(
            "console",
            lambda msg: (
                errors.append(msg.text[:100])
                if msg.type == "error" and not msg.text.startswith("Failed to load resource")
                else None
            ),
        )

    inspect(page)
    page.context.on("page", inspect)
    yield page
    assert not errors, errors
    assert not external, external

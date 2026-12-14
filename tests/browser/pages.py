"""Drive the live application with the same controls available to a local reviewer."""

import os
from pathlib import Path

from playwright.sync_api import expect


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def link(page, name):
    return page.get_by_role("link", name=name, exact=True)


def login(page, site, role="reviewer"):
    page.goto(site.url + "/")
    page.get_by_label("访问令牌", exact=True).fill(site.tokens[role])
    button(page, "进入工作台").click()
    expect(page.get_by_role("heading", name="订单工作台", exact=True)).to_be_visible()
    assert site.tokens[role] not in page.url + page.content()


def evidence(page, name):
    root = os.environ.get("BUSCONFIG_UI_EVIDENCE_DIR")
    if not root:
        return
    path = Path(root)
    path.mkdir(exist_ok=True, parents=True)
    page.screenshot(path=path / (name + ".png"), animations="disabled")
    if name in {
        "compare",
        "mobile-comparison",
        "mobile-long",
        "stale",
        "mapping",
        "knowledge",
        "missing",
    }:
        page.screenshot(path=path / (name + "-full.png"), animations="disabled", full_page=True)
    if name == "compare":
        (path / "comparison-tree.txt").write_text(
            page.locator("main").aria_snapshot(), encoding="utf-8"
        )
        metrics = page.evaluate("""() => {
            const e = performance.getEntriesByType('navigation')[0]
            return [e.responseStart, e.domContentLoadedEventEnd, e.loadEventEnd,
                document.querySelectorAll('*').length, innerWidth, document.body.scrollWidth]
        }""")
        print("time to response, DOM ready, load in ms, nodes, viewport and body width", metrics)


def choose(page, revision, reason):
    radio = page.get_by_role("radio", name="选择 " + revision, exact=True)
    radio.focus()
    page.keyboard.press("Space")
    expect(radio).to_be_checked()
    page.get_by_label("变更理由", exact=True).fill(reason)
    button(page, "预览影响").click()
    dialog = page.get_by_role("dialog", name="变更预览")
    expect(dialog).to_be_visible()
    expect(dialog).to_contain_text(revision)
    return dialog


def save(page, revision):
    old = page.url
    button(page, "确认变更").click()
    expect(page).not_to_have_url(old)
    expect(page.get_by_role("radio", name="选择 " + revision, exact=True)).to_be_checked()
    expect(page.get_by_text("选择已保存", exact=True)).to_be_visible()

"""Follow individual blockers to the right row in the live decision page."""

from playwright.sync_api import expect

from tests.browser.pages import button, evidence, link, login
from tests.http_cases import start
from tests.integration.test_native_profiles import LOGIC, REVISION, workbook
from tests.integration.test_native_profiles_http import run_sources, scoped_trial
from tests.integration.test_row_issue_evidence import baseline_sources
from tests.integration.test_source_behavior_http import SIGNALS, source_pair


def test_duplicate_baseline_links_open_only_their_native_row(site, release, tmp_path, tab):
    label = "<b>Pond</b>"
    _, _, info = run_sources(site, release, baseline_sources(tmp_path, label))
    login(tab, site, "viewer")
    tab.goto(site.url + "/app/decisions/" + info["decision_revision_id"])
    expect(button(tab, "批准此版本")).to_be_disabled()
    rows = tab.locator("article.residual")
    assert rows.count() == 2
    issues = {i["issue_id"]: i for i in info["issues"]}
    visited = set()
    for row in info["residual_evidence"]:
        cells = {b["block_id"]: b["locator"]["cells"][0] for b in row["blocks"]}
        [number] = {cell[1:] for cell in cells.values()}
        if number == "6":
            tab.set_viewport_size({"width": 390, "height": 844})
        for finding in row["source_issues"]:
            issue = issues[finding["issue_id"]]
            card = tab.locator("#issue-" + issue["issue_id"])
            expect(card.get_by_text(issue["code"], exact=True)).to_be_visible()
            for block_id in finding["block_ids"]:
                expect(card).to_contain_text(cells[block_id])
            origin = link(card, "查看原始行")
            if issue["code"] == "CURRENT_DESCRIPTION_MISSING":
                origin.focus()
                tab.keyboard.press("Enter")
            else:
                origin.click()
            target = rows.filter(has=tab.locator(":target"))
            expect(target).to_have_count(1)
            expect(target.locator(":target")).to_be_focused()
            expect(target.locator(":target")).to_contain_text("logic · logic.xlsx · " + REVISION)
            expect(target.get_by_text("logic · A" + number, exact=True)).to_be_in_viewport()
            expect(target.get_by_text("logic · E" + number, exact=True)).to_be_in_viewport()
            expect(target).to_contain_text(label)
            expect(target.get_by_text("Pond", exact=True)).to_have_count(0)
            expect(target).to_contain_text("BASELINE MICA-A")
            expect(target).to_contain_text("WATER-1" if number == "5" else "WATER-2")
            expect(target).not_to_contain_text("WATER-2" if number == "5" else "WATER-1")
            expect(target).to_contain_text("under-seat" if number == "5" else "ceiling")
            visited.add(issue["issue_id"])
        evidence(tab, "baseline-row-" + number)
        block = target.locator("article.excerpt").filter(has_text="logic · E" + number)
        block.get_by_text("来源定位", exact=True).click()
        expect(block.get_by_text("logic.xlsx · " + REVISION, exact=False)).to_be_visible()
        assert tab.evaluate("document.body.scrollWidth <= innerWidth")
    assert visited == {
        i
        for i, record in issues.items()
        if record["code"] in {"BASELINE_MISSING", "CURRENT_DESCRIPTION_MISSING"}
    }


def test_repeated_baseline_spans_from_function_review(site, release, tmp_path, tab):
    line = "基线 MICA-A"
    source = LOGIC | {"Control description": f"  {line}\n{line}"}
    docs = [scoped_trial(tmp_path)[0], workbook(tmp_path, "logic", source)]
    _, _, info = run_sources(site, release, docs)
    login(tab, site)
    page = site.url + "/app/decisions/" + info["decision_revision_id"]
    tab.goto(page)
    link(tab, "审核 F-LEVEL").click()
    [row] = info["residual_evidence"]
    seen = set()
    for finding in row["source_issues"]:
        if not finding["clauses"]:
            continue
        [clause] = finding["clauses"]
        span = clause["source_span"]["text_span"]
        card = tab.locator("#issue-" + finding["issue_id"])
        assert f"第 {span['start'] + 1}–{span['end']} 个字符" in card.inner_text()
        seen.add(span["start"])
    assert seen == {2, 3 + len(line)}
    card.scroll_into_view_if_needed()
    evidence(tab, "baseline-links")
    link(card, "查看原始行").click()
    expect(tab.locator("article.residual :target")).to_be_focused()
    assert tab.url.startswith(page + "#source-")
    expect(tab.get_by_text("logic · A4", exact=True).last).to_be_in_viewport()


def test_validator_conflict_shows_each_action_on_decision_and_function(
    site, release, tmp_path, tab
):
    _, _, info = run_sources(site, release, source_pair(tmp_path), SIGNALS)
    [issue] = [i for i in info["issues"] if i["code"] == "SOURCE_CONFLICT"]
    login(tab, site, "viewer")
    page = site.url + "/app/decisions/" + info["decision_revision_id"]
    tab.goto(page)
    card = tab.locator("#issue-" + issue["issue_id"])
    for kind in ("decision", "function"):
        if kind == "function":
            tab.set_viewport_size({"width": 390, "height": 844})
            link(tab, "审核 F-LEVEL").click()
        expect(card).to_contain_text("logic · E4")
        expect(card).to_contain_text("第 90–127 个字符")
        expect(card).to_contain_text("第 129–177 个字符")
        text = card.inner_text()
        assert text.index("90–127") < text.index("129–177")
        expect(card).not_to_contain_text("logic · E5")
        expect(card.get_by_role("link", name="查看原始行", exact=True)).to_have_count(1)
        card.scroll_into_view_if_needed()
        evidence(tab, "source-action-" + kind)
        link(card, "查看原始行").focus()
        tab.keyboard.press("Enter")
        row = tab.locator("article.residual").filter(has=tab.locator(":target"))
        expect(row.locator(":target")).to_be_focused()
        expect(row).to_contain_text("WHEN POWER = TRUE THEN SET LAMP = TRUE")
        expect(row).to_contain_text("WHEN NOT(NOT(POWER = TRUE)) THEN SET LAMP = FALSE")
        assert tab.url.startswith(page + "#source-")
        assert tab.evaluate("document.body.scrollWidth <= innerWidth")


def test_uncovered_requirement_keeps_the_order_link_outside_its_function(
    site, tab, release, review_bundle
):
    view = start(site, release, review_bundle, "review-tag")
    rid = view["decision_revision_id"]
    path = "/decisions/" + rid
    decision = site.get(path)
    [problem] = [i for i in decision["issues"] if i["code"] == "UNCOVERED_REQUIREMENT"]
    row = site.get(path + "/functions/F-TAG")
    assert problem["resolution_target"] in {q["requirement_id"] for q in row["requirements"]}
    other = site.get(path + "/functions/F-LEVEL")
    assert not other["requirements"] and other["packet"] is None
    login(tab, site, "viewer")
    order = site.url + "/app" + path
    card = tab.locator(f'[id="issue-{problem["issue_id"]}"]')
    for fid in ("F-LEVEL", "F-TAG"):
        tab.goto(order + "/functions/" + fid)
        expect(card).to_contain_text("UNCOVERED_REQUIREMENT")
        if fid == "F-LEVEL":
            expect(card).to_contain_text("全单需求")
            expect(card).not_to_contain_text("logic · B4")
            expect(tab.locator(".evidence")).to_contain_text("trim · B6")
        else:
            expect(card).to_contain_text("logic · B4")
            expect(tab.locator(".evidence")).to_contain_text("logic · B4")
        link(card, "查看原始行").focus()
        tab.keyboard.press("Enter")
        row = tab.locator("article.residual").filter(has=tab.locator(":target"))
        expect(row.locator(":target")).to_be_focused()
        expect(row).to_contain_text("logic · B4")
        assert tab.url.startswith(order + "#source-")
        expect(card).to_contain_text("logic · B4")

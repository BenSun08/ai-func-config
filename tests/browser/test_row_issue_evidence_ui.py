"""Follow individual blockers to the right row in the live decision page."""

from playwright.sync_api import expect

from tests.browser.pages import button, evidence, link, login
from tests.integration.test_native_profiles import LOGIC, REVISION, workbook
from tests.integration.test_native_profiles_http import run_sources, scoped_trial
from tests.integration.test_row_issue_evidence import baseline_sources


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

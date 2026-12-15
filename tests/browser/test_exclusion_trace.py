"""Check each reported exclusion against the underlying, versioned assessment."""

import pytest

from tests.browser.pages import link, login
from tests.http_cases import start


@pytest.mark.parametrize("name,owner", [("review-gap", "F-TAG"), ("M35-r1", "F-BEACON")])
def test_exclusion_evidence_reachable_by_check_id(tab, site, release, review_bundle, name, owner):
    decision = start(site, release, review_bundle, name)
    rid = decision["decision_revision_id"]
    page = site.get(f"/decisions/{rid}/functions/{owner}")
    preparation = site.runner.repo.evidence(rid).preparation
    packet = preparation.packets[owner]
    checks = {
        check.check_id: check
        for record in preparation.assessments[packet.context.context_hash]
        for check in record.checks
    }
    cited = {ref for issue in decision["issues"] for ref in issue["evidence_ids"] if ref in checks}
    assert cited and page["exclusions"] and not page["candidates"]
    assert any(checks[ref].proven_failure for ref in cited)
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 " + owner).click()
    assert tab.get_by_role("radio").count() == 0
    assert not tab.locator("select[name=check]").count()
    displayed = tab.locator(".issue:has-text('硬条件不符')").all_text_contents()
    assert displayed
    disclosure = (
        tab.locator("article.issue")
        .filter(has_text=checks[sorted(cited)[0]].config_revision_id)
        .first
    )
    disclosure.get_by_text("查看完整检查与证据编号", exact=True).click()
    assert disclosure.locator("details[open] pre").is_visible()
    assert sorted(cited)[0] in disclosure.locator("details[open] pre").inner_text()
    details = {item["check_id"]: item for item in page["differences"]}
    for exclusion in page["exclusions"]:
        candidate = exclusion["candidate"]["config_revision_id"]
        for item in page.get("excluded_checks", {}).get(candidate, ()):
            assert item["config_revision_id"] == candidate
            assert item["manual_available"] is False
            details[item["check_id"]] = item
    assert cited <= details.keys()
    for ref in cited:
        expected = checks[ref].model_dump(mode="json")
        assert expected.items() <= details[ref].items()
        assert any(ref in text and checks[ref].config_revision_id in text for text in displayed)

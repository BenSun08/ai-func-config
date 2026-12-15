"""A source review may be the only evidence of a retired interpretation."""

import pytest

from busconfig.domain.order_sources import LINK_POLICY
from busconfig.orders import mica_v2
from tests.http_cases import create
from tests.integration.test_binding_placeholders import _sources
from tests.integration.test_link_policy_intake import _old_reader, _post
from tests.integration.test_native_profiles_http import run_sources


@pytest.mark.parametrize("partial", [True, False])
def test_old_unnamed_link_policy_with_retired_review_requires_full_upload(
    site, tmp_path, release, monkeypatch, partial
):
    docs = _sources(tmp_path, "DIAL-A", mixed=False)
    with monkeypatch.context() as old, _old_reader(old):
        old.setattr(mica_v2, "placeholder", lambda value: False)
        _, _, parent = run_sources(site, release, docs)
        assert parent["can_approve"]
        [binding] = [f for f in parent["facts"] if f["property"] == "binding"]
        command = dict(
            kind="fact",
            fact_id=binding["fact_id"],
            value="UNKNOWN",
            expected_generation=1,
            expected_decision_revision_id=parent["decision_revision_id"],
            reason="Retained old value",
            basis="Historical synthetic trial",
        )
        path = "/orders/TRIAL/clarifications"
        answer = site.post(path, "old", command)
    repo = site.runner.repo
    before = repo.snapshot("TRIAL", 2)
    assert "link_policy" not in before.context
    assert before.context["review"]["facts"][0]["value"] == "UNKNOWN"
    revision = answer["decision_revision_id"]
    assert site.get("/decisions/" + revision)["validation_outdated"]
    if partial:
        result = _post(site, docs[:1], "partial", 2, 409, parent=revision)
        assert result["code"] == "WORKBOOK_READER_CHANGED"
        assert repo.state("TRIAL").input_generation == 2
    fresh = _post(site, docs, "refresh", 2, parent=revision)
    assert fresh["input_generation"] == 3
    assert "review" not in repo.snapshot("TRIAL", 3).context
    assert site.post(path, "old", command) == answer
    assert repo.snapshot("TRIAL", 2) == before
    assert _post(site, docs, "refresh", 2, parent=revision) == fresh
    assert _post(site, docs, "repeat", 3, 409, parent=revision)["code"] == "UNCHANGED_INPUT"


def test_catalog_assignment_can_change_when_unbound_source_gets_its_first_release(
    site, tmp_path, release
):
    docs = _sources(tmp_path, "DIAL-A", mixed=False)
    create(site)
    assert _post(site, docs, "before", 0)["input_generation"] == 1
    repo = site.runner.repo
    unbound = repo.snapshot("TRIAL", 1)
    assert unbound.context["link_policy"] == LINK_POLICY
    repo.install(release)
    command = dict(
        knowledge_snapshot_id=release.snapshot_id,
        expected_generation=1,
        expected_decision_revision_id=None,
    )
    change = site.post("/orders/TRIAL/context", "assign", dict(command, reason="First catalog"))
    assert change["input_generation"] == 2
    assert "link_policy" not in repo.snapshot("TRIAL", 2).context
    assert repo.snapshot("TRIAL", 1) == unbound
    job = site.post("/orders/TRIAL/runs", "run", dict(command, expected_generation=2), 202)
    assert site.drain(job["run_id"])["status"] == "SUCCEEDED"

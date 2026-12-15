"""A first approval and the workbench must agree after a component upgrade."""

import pytest

from busconfig.validation import behavior, candidate, composition
from tests.http_cases import start
from tests.integration.test_export_api import approve_request


@pytest.mark.parametrize(
    "component", [candidate, behavior, composition], ids=["candidate", "behavior", "composition"]
)
def test_single_component_upgrade_requires_new_report(
    site, release, review_bundle, monkeypatch, component
):
    base = start(site, release, review_bundle, "complete")
    revision = base["decision_revision_id"]
    path = "/decisions/" + revision
    assert base["can_approve"] and not base["validation_outdated"]
    repo = site.runner.repo
    previous = repo.report(revision)
    with monkeypatch.context() as patch:
        patch.setattr(component, "VERSION", component.VERSION + "-new")
        state = site.get(path)
        assert (
            not state["can_approve"] and state["validation_outdated"] and state["state"] == "DRAFT"
        )
        assert state["approval_eligible"] and state["validation_hash"] == base["validation_hash"]
        payload = dict(
            expected_generation=1,
            payload_hash=base["payload_hash"],
            validation_hash=base["validation_hash"],
            reason="Pre-upgrade page",
        )
        assert (
            site.post(path + "/approvals", "stale", payload, 409)["code"]
            == "REPORT_REPLAY_MISMATCH"
        )
        assert not site.get("/orders/TRIAL")["current_approval"]
        run = site.post(
            "/orders/TRIAL/runs",
            "new",
            dict(
                expected_generation=1,
                expected_decision_revision_id=revision,
                knowledge_snapshot_id=release.snapshot_id,
            ),
            202,
        )
        outcome = site.drain(run["run_id"])
        assert outcome["status"] == "SUCCEEDED"
        new = outcome["result_revision_id"]
        assert repo.report(new).validator_version != previous.validator_version
        result = site.get("/decisions/" + new)
        assert result["can_approve"] and not result["validation_outdated"]
        approval = approve_request(site, result)
    assert site.get("/decisions/" + new)["state"] == "APPROVED"
    assert approve_request(site, result) == approval
    assert repo.report(revision) == previous

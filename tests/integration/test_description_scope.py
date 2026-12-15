"""A subordinate action needs its enclosing condition on every supported Mica sheet."""

import pytest

from busconfig.domain import order_sources
from busconfig.orders import linker
from busconfig.validation import order as validator
from busconfig.workflow import jobs
from tests.integration.test_export_api import approve_request
from tests.integration.test_link_policy_intake import _post
from tests.integration.test_native_profiles import SWITCH, read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial
from tests.level_cases import switch_release

WHILE = "Tide step. While the gallery is awake advance through 0/2/5/0, once per actuation."
REST = "SET ignore_asleep = TRUE\nSET mechanism = momentary\nSET binding = DIAL-A"


def _logic(folder, text):
    return workbook(
        folder,
        "logic",
        {"Item": "Shelf light", "Control description": text, "Reset on CLEAR": None},
        version="v1",
    )


@pytest.mark.parametrize(
    "leader", [WHILE, "WHEN POWER = TRUE THEN SET L = TRUE", "When sufficiently bright"]
)
@pytest.mark.parametrize("separator", ["\r\n\t", "\n  ", "\n\u2002", "\n\n\u00a0"])
def test_v1_scope_survives_exact_native_segmentation(tmp_path, release, leader, separator):
    text = leader + separator + REST
    order = read(release, _logic(tmp_path, text), signal_ids=("POWER", "L"))
    [child] = [c for c in order.clauses if c.raw_text == "SET ignore_asleep = TRUE"]
    assert child.disposition == "UNRESOLVED"
    assert child.source_span.text_span.start == len(leader + separator)
    assert child.clause_id in {r.clause_id for r in order.residual_demands}
    assert any(child.clause_id in issue.evidence_ids for issue in order.issues)
    assert not any(f.property == "ignore_asleep" for f in order.facts)
    assert order.context.link_policy == "order-link-v4"
    assert "order-link-v4" in jobs.execution_version().split("/")


def _sources(folder, mixed, indent):
    docs = [scoped_trial(folder)[0], _logic(folder, WHILE + "\n" + indent + REST)]
    if mixed:
        row = SWITCH | {"Component ID": "MICA-SHELF", "Controlled state sequence": "0/2/5/0"}
        docs.append(workbook(folder, "switches", row))
    return docs


@pytest.mark.parametrize("mixed", [False, True])
@pytest.mark.parametrize("indent", ["", "   "])
def test_real_signature_preserves_the_description_scope(tmp_path, site, release, mixed, indent):
    if mixed:
        release = switch_release(tmp_path)
    preview, run, info = run_sources(site, release, _sources(tmp_path, mixed, indent))
    if not indent:
        assert run["status"] == "SUCCEEDED"
        assert info["selections"] == {"F-LEVEL": "LEVEL-A.1"}
        assert approve_request(site, info)["validation_hash"] == info["validation_hash"]
        return
    assert "UNPARSED_REQUIREMENT" in {i["code"] for i in preview["issues"]}
    assert run["status"] == "WAITING_REVIEW" and not info["selections"]
    assert not any(f["property"] == "ignore_asleep" for f in info["facts"])
    deny_signature(site, info)


def test_previous_link_marker_cannot_survive_partial_upload(site, release, tmp_path, monkeypatch):
    docs = scoped_trial(tmp_path)
    with monkeypatch.context() as old:
        for module in (linker, order_sources, validator):
            old.setattr(module, "link_policy", lambda order, registry=None: "order-link-v2")
        preview, _, info = run_sources(site, release, docs)
        assert info["can_approve"]
    rid = info["decision_revision_id"]
    old = site.get("/decisions/" + rid)
    assert old["validation_outdated"] and old["source_problem"] == "WORKBOOK_READER_CHANGED"
    assert not old["can_approve"]
    assert (
        _post(site, docs[:1], "partial", status=409, parent=rid)["code"]
        == "WORKBOOK_READER_CHANGED"
    )
    assert _post(site, docs, "whole", parent=rid)["input_generation"] == 2
    assert site.runner.repo.snapshot("TRIAL", 2).context["link_policy"] == "order-link-v4"
    assert site.get("/orders/TRIAL/imports/IN-1") == preview


@pytest.mark.parametrize("first", [True, False])
def test_unparsed_tail_is_retained_without_changing_unaffected_receipts(tmp_path, release, first):
    qualifier, statement = "No controlled form for this line", "SET mechanism = momentary"
    text = "\n".join([qualifier, statement] if first else [statement, qualifier]) + "\n \t"
    order = read(release, _logic(tmp_path, text))
    [unparsed] = [c for c in order.clauses if c.raw_text == qualifier]
    assert unparsed.disposition == "UNRESOLVED"
    assert unparsed.clause_id in {d.clause_id for d in order.residual_demands}
    assert order.context.link_policy == ("order-link-v4" if first else None)
    [action] = [c for c in order.clauses if c.raw_text == statement]
    assert action.disposition == ("UNRESOLVED" if first else "PARSED")

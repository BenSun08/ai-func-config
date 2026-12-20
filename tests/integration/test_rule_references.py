"""A knowledge rule may share a spelling with another entity in the same decision."""

import json
from contextlib import closing
from hashlib import sha256
from io import BytesIO

import pytest
from openpyxl import load_workbook

from busconfig.export.worker import ExportWorker
from busconfig.review.branch_history import rejected_dependencies
from tests.integration.test_export_worker import job_for
from tests.integration.test_native_profiles_http import deny_signature, run_sources
from tests.integration.test_negative_activation import (
    ABSENT,
    TAG,
    _indicator,
    _logic,
    _rule,
    _trim,
    render_indicator_rules,
    render_lamp_demand,
)
from tests.integration.test_workbook_export import produce, read_tables


def indicator_rules(folder, identifier, both=True):
    """Both tag choices require an indicator. Each has its own reviewed rule row."""
    return _rename_rule(render_indicator_rules(folder), identifier, both=both)


def _rename_rule(path, identifier, *, both=False):
    inputs = json.loads(path.read_bytes())
    target = path.parent / inputs["experience"]["original_path"]
    with closing(load_workbook(target)) as book:
        sheet = book["Rules"]
        sheet["C2"] = identifier
        if both:
            row = [cell.value for cell in sheet[2]]
            row[0], row[2] = "WAX-INDICATOR", "WAX-INDICATOR.1"
            action = json.loads(row[8])
            action["parent"]["config_revision_id"] = "WAX.1"
            row[8] = json.dumps(action)
            row[11:13] = ("Indicator trial R2", "The wax tag also needs an indicator.")
            sheet.append(row)
        book.save(target)
    inputs["experience"]["byte_hash"] = "sha256:" + sha256(target.read_bytes()).hexdigest()
    path.write_text(json.dumps(inputs))
    return path


def rejected_rules(site, tmp_path, native_bundle, identifier="F-LAMP", *, signed=True):
    release = _rule(tmp_path, native_bundle, lambda folder: indicator_rules(folder, identifier))
    docs = _indicator(tmp_path, "chalk", ABSENT)
    if signed:
        docs[0] = _trim(tmp_path, "Stop request", "Call lamp")
    _, _, decision = run_sources(site, release, docs)
    plan = site.runner.repo.evidence(decision["decision_revision_id"]).plan
    assert plan.search.complete and not plan.selections and not plan.dependency_edges
    assert {b.choices[0].config_revision_id for b in plan.rejected_branches} == {"WAX.1", "INK.2"}
    assert all(len(b.choices) == 1 for b in plan.rejected_branches)
    failures = [i for i in plan.issues if i.code == "DEPENDENCY_CONFLICT"]
    assert len(failures) == 2
    by_parent = {}
    for rule in release.contents.rules.rules:
        [issue] = [i for i in failures if rule.source_block_id in i.evidence_ids]
        assert rule.rule_revision_id in issue.evidence_ids
        by_parent[rule.action.parent.config_revision_id] = (issue, rule)
    assert len({issue.issue_id for issue, _ in by_parent.values()}) == 2
    deny_signature(site, decision)
    return decision, by_parent


def test_excluded_function_is_not_a_rule_reference(site, tmp_path, native_bundle):
    decision, branches = rejected_rules(site, tmp_path, native_bundle)
    proof = site.runner.repo.evidence(decision["decision_revision_id"])
    notes = rejected_dependencies(proof)
    for parent, (issue, _) in branches.items():
        assert "F-LAMP" in issue.evidence_ids
        assert f"（{parent}）" in notes[issue.issue_id]


@pytest.mark.parametrize(
    "identifier, signed",
    [("F-LAMP", True), ("F-LAMP", False), ("WAX.1", True), ("MICA-FIT-LIGHT.1", True)],
)
def test_export_cites_the_correct_rule_and_distinct_evidence(
    site, tmp_path, native_bundle, identifier, signed
):
    decision, branches = rejected_rules(site, tmp_path, native_bundle, identifier, signed=signed)
    repo = site.runner.repo
    revision = repo.revision(decision["decision_revision_id"])
    path = tmp_path / "guard-ids.xlsx"
    tables = produce(repo, revision, path)
    results, evidence, issues, _, _ = tables
    index = {r["evidence_key"]: r for r in evidence if r["evidence_key"]}
    assert len(index) == sum(bool(r["evidence_key"]) for r in evidence)
    assert len([r for r in index.values() if r["record_id"] == identifier]) == 2
    for parent, (issue, rule) in branches.items():
        [row] = [r for r in issues if r["issue_id"] == issue.issue_id]
        keys = row["evidence_keys"].split()
        assert len(set(keys)) == row["link_count"] == len(keys)
        links = [index[k] for k in keys]
        assert {e["record_id"] for e in links} == set(issue.evidence_ids)
        [trigger] = [e for e in links if e["entry_kind"] == "RULE"]
        assert trigger["record_id"] == rule.rule_revision_id
        [source] = [e for e in links if e["entry_kind"] == "RULE_SOURCE"]
        assert source["record_id"] == rule.source_block_id
        assert trigger["evidence_keys"] == source["evidence_key"]
        owners = [e["record_id"] for e in links if e["entry_kind"] == "FUNCTION"]
        assert owners == (["F-LAMP"] if signed else [])
        assert f"（{parent}）" in row["message"]
        assert row["function_id"] == "F-LAMP"
        if signed:
            assert any(
                e["entry_kind"] == "MAPPING_POLICY" and e["record_id"] == "MICA-FIT-LIGHT.1"
                for e in links
            )
        assert all(e["entry_kind"] != "DEFINITION" for e in links)
    for row in results:
        [definition] = [
            index[k] for k in row["evidence_keys"].split() if index[k]["entry_kind"] == "DEFINITION"
        ]
        assert definition["record_id"] == row["config_revision_id"]
    endpoint = job_for(site, decision)
    assert ExportWorker(repo, site.runner.store).run_once().status == "READY"
    file = site.client.get(endpoint + "?download=true", headers=site.headers(role="viewer"))
    assert file.status_code == 200 and file.content == path.read_bytes()
    assert read_tables(BytesIO(file.content), "DRAFT — UNRESOLVED", revision) == tables


def test_signed_revision_with_an_inactive_homonymous_rule(site, tmp_path, native_bundle):
    from tests.integration.test_export_api import approve_request

    release = _rule(tmp_path, native_bundle, lambda p: indicator_rules(p, "F-LAMP", both=False))
    docs = _indicator(tmp_path, "chalk", ABSENT)
    docs[0] = _trim(tmp_path, "Stop request", "Call lamp")
    _, _, decision = run_sources(site, release, docs)
    assert decision["can_approve"] and decision["selections"] == {"F-TAG": "WAX.1"}
    approval = approve_request(site, decision)
    endpoint = job_for(site, decision, kind="APPROVED")
    repo = site.runner.repo
    assert ExportWorker(repo, site.runner.store).run_once().status == "READY"
    job = site.get(endpoint)
    assert job["manifest"]["validation_hash"] == approval["validation_hash"]
    rid = decision["decision_revision_id"]
    assert site.get("/orders/TRIAL")["current_approval"]["decision_revision_id"] == rid
    path = tmp_path / "signed.xlsx"
    rows, evidence, issues, _, _ = produce(repo, repo.revision(rid), path, kind="APPROVED")
    assert not issues and [r["config_revision_id"] for r in rows if r["selected"]] == ["WAX.1"]
    assert {e["entry_kind"] for e in evidence if e["record_id"] == "F-LAMP"} == {"FUNCTION", "RULE"}
    raw = site.client.get(endpoint + "?download=true", headers=site.headers(role="viewer"))
    assert raw.status_code == 200 and raw.content == path.read_bytes()


def test_active_edge_cites_rule_even_when_a_function_has_its_id(
    db, tmp_path, review_bundle, review_case
):
    from busconfig.review.service import replace_selection
    from tests.integration.test_review_service import choose
    from tests.review_cases import start_order

    release = _rule(tmp_path, review_bundle, lambda p: indicator_rules(p, "F-LAMP", both=False))
    repo, base = start_order(db, release, review_case("review-indicator"))
    draft = replace_selection(choose(base, "INK.2"), repo)
    assert dict(draft.payload.selections) == {"F-TAG": "INK.2", "F-LAMP": "DC.1"}
    rows, evidence, issues, _, _ = produce(repo, draft, tmp_path / "enabled.xlsx")
    index = {e["evidence_key"]: e for e in evidence if e["evidence_key"]}
    [edge] = [e for e in evidence if e["entry_kind"] == "DEPENDENCY"]
    assert edge["function_id"] == "F-TAG" and edge["target"] == "F-LAMP"
    groups = [
        edge["evidence_keys"],
        *(r["demand_keys"] for r in rows if r["function_id"] == "F-LAMP"),
    ]
    assert len(groups) == 3
    for refs in groups:
        matches = [
            index[k]["entry_kind"] for k in refs.split() if index[k]["record_id"] == "F-LAMP"
        ]
        assert matches == ["RULE"]
    # The demonstration deliberately leaves other functions unsettled.
    report = repo.report(draft.decision_revision_id)
    assert {r["issue_id"] for r in issues} == {
        i.issue_id for i in (*draft.payload.issues, *report.issues)
    }
    assert any(i["code"] == "DEMAND_UNDETERMINED" for i in issues)
    assert all(i["code"] != "DEPENDENCY_CONFLICT" for i in issues)


@pytest.mark.parametrize("identifier", ["F-CALL", "WAX.1", "LIGHT.1"])
def test_unknown_rule_condition_follows_its_effect(site, tmp_path, native_bundle, identifier):
    """The unresolved socket rule affects the lamp regardless of its name."""
    from busconfig.export.report import Projection
    from busconfig.export.snapshot import resolve

    release = _rule(
        tmp_path,
        native_bundle,
        lambda folder: _rename_rule(render_lamp_demand(folder), identifier),
    )
    [rule] = release.contents.rules.rules
    assert rule.action.function_id == "F-LAMP"
    docs = [
        _trim(tmp_path, "Stop request", "Call lamp"),
        _logic(tmp_path, [("Route tag", "F-TAG", "MICA-TAG", TAG)]),
    ]
    _, _, decision = run_sources(site, release, docs)
    deny_signature(site, decision)
    repo = site.runner.repo
    rid = decision["decision_revision_id"]
    revision = repo.revision(rid)
    [question] = [
        i
        for i in revision.payload.issues
        if i.code == "UNKNOWN_REQUIRED_FIELD" and rule.source_block_id in i.evidence_ids
    ]
    assert question.resolution_target == identifier and "socket" in question.message
    rows, evidence, issues, _, _ = produce(repo, revision, tmp_path / "question.xlsx")
    [problem] = [i for i in issues if i["issue_id"] == question.issue_id]
    assert problem["resolution_target"] == identifier
    assert problem["function_id"] == "F-LAMP"
    assert set(problem["config_revision_ids"].split()) == {"DC.1", "PULSE.1"}
    [source] = [r for r in evidence if r["record_id"] == rule.source_block_id]
    assert source["entry_kind"] == "RULE_SOURCE"
    assert source["evidence_key"] in problem["evidence_keys"].split()
    for row in rows:
        owns = row["function_id"] == "F-LAMP"
        assert (problem["issue_key"] in (row["issue_keys"] or "").split()) is owns
        assert (question.message in (row["missing_conflicts"] or "")) is owns
    if identifier == "LIGHT.1":
        snapshot = resolve(repo, revision, repo.report(rid), "DRAFT", "CURRENT")
        for version in ("workbook-v1", "workbook-v2", "workbook-v3"):
            prior = Projection(snapshot, version=version).build()
            [old] = [r for r in prior.issues if r["issue_id"] == question.issue_id]
            assert old["resolution_target"] == identifier
            assert old["function_id"] is None and old["config_revision_ids"] is None

"""The failed alternative must remain attributable without becoming a current rule."""

import pytest

from busconfig.export.workbook import render_workbook, verify_workbook
from busconfig.settings import load_settings
from busconfig.workflow.runner import Runner
from tests.integration.test_native_profiles_http import deny_signature, run_sources
from tests.integration.test_negative_activation import (
    ABSENT,
    _indicator,
    _rule,
    _trim,
    render_indicator_rules,
)
from tests.integration.test_workbook_export import read_tables


def rejected_indicator(site, tmp_path, native_bundle, *, signed):
    release = _rule(tmp_path, native_bundle, render_indicator_rules)
    docs = _indicator(tmp_path, "chalk", ABSENT)
    if signed:
        docs[0] = _trim(tmp_path, "Stop request", "Call lamp")
    settings = load_settings({"BUSCONFIG_SEARCH_MAX_NODES": "2"})
    site.app.state.runner = Runner(site.runner.repo, site.runner.store, settings=settings)
    _, run, decision = run_sources(site, release, docs)
    rid = decision["decision_revision_id"]
    proof = site.runner.repo.evidence(rid)
    plan = proof.plan
    assert run["status"] == "WAITING_REVIEW" and plan.search.budget_exhausted
    assert (
        not plan.selections and not plan.active_derived_requirements and not plan.dependency_edges
    )
    [branch] = plan.rejected_branches
    assert branch.choices[0].config_revision_id == "INK.2"
    [problem] = [i for i in plan.issues if i.code == "DEPENDENCY_CONFLICT"]
    assert "INDICATOR.1" in problem.evidence_ids
    assert problem in site.runner.repo.report(rid).issues
    deny_signature(site, decision)
    return rid, problem


@pytest.mark.parametrize("signed", [False, True])
def test_draft_keeps_conditional_failure_separate_from_final_demand(
    site, tmp_path, native_bundle, signed
):
    rid, problem = rejected_indicator(site, tmp_path, native_bundle, signed=signed)
    repo = site.runner.repo
    decision, report = repo.revision(rid), repo.report(rid)
    file = tmp_path / "guard.xlsx"
    record = render_workbook(decision, report, file, repo=repo)
    title = "DRAFT — UNRESOLVED"
    assert verify_workbook(file, decision, report, record, repo=repo)["label"] == title
    results, evidence, issues, _, manifest = read_tables(file, title, decision)
    [row] = [i for i in issues if i["issue_id"] == problem.issue_id]
    assert row["severity"] == "BLOCKING" and problem.message in row["message"]
    assert "已拒绝的搜索分支" in row["message"] and "INK.2" in row["message"]
    assert row["link_count"] == len(problem.evidence_ids)
    assert any(
        i["entry_kind"] == "REJECTED_BRANCH" and "INK.2" in i["candidate_value"] for i in evidence
    )
    targets = [r for r in results if r["function_id"] == "F-LAMP"]
    assert len(targets) == 2 and all(row["message"] in r["missing_conflicts"] for r in targets)
    assert any(m["key"] == "workbook_version" and m["value"] == "workbook-v2" for m in manifest)
    assert problem in repo.report(rid).issues


def test_original_draft_reopens_at_its_own_size_limit(site, tmp_path, native_bundle, monkeypatch):
    from busconfig.export import integrity
    from busconfig.export.report import Projection
    from busconfig.export.snapshot import resolve
    from busconfig.export.text import physical
    from busconfig.export.workbook import receipt

    rid, problem = rejected_indicator(site, tmp_path, native_bundle, signed=False)
    repo = site.runner.repo
    decision, report = repo.revision(rid), repo.report(rid)
    snapshot = resolve(repo, decision, report, "DRAFT", "CURRENT")
    prior = Projection(snapshot, version="workbook-v1").build()
    [row] = [i for i in prior.issues if i["issue_id"] == problem.issue_id]
    assert row["message"] == problem.message
    raw = integrity.package(prior, physical(prior))
    path = tmp_path / "original.xlsx"
    path.write_bytes(raw)
    record = receipt(snapshot, raw, path.name)
    monkeypatch.setattr(integrity, "MAX_OBJECT", len(raw))
    verified = verify_workbook(path, decision, report, record, repo=repo)
    assert verified["decision_revision_id"] == rid and not verified["selected_count"]
    assert path.read_bytes() == raw

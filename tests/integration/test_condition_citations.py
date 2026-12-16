"""A saved conflict may cite the same identifier in two independent roles."""

import json
from contextlib import closing

import pytest
from openpyxl import load_workbook

from busconfig.domain.order_sources import order_id
from busconfig.export.integrity import package
from busconfig.export.report import Projection
from busconfig.export.snapshot import resolve
from busconfig.export.text import physical
from busconfig.export.workbook import receipt, render_workbook, verify_workbook
from busconfig.export.worker import ExportWorker
from tests.integration.test_export_worker import job_for
from tests.integration.test_native_profiles import read
from tests.integration.test_native_profiles_http import deny_signature, run_sources
from tests.integration.test_negative_activation import (
    ABSENT,
    _indicator,
    _rule,
    _trim,
    render_lamp_demand,
)
from tests.integration.test_rule_references import _rename_rule, indicator_rules
from tests.integration.test_workbook_export import produce
from tests.integration.test_workbook_integrity import index_of, verify_mutation
from tests.review_cases import start_order


def _nested_demand(path):
    # Even a decisive first operand retains evidence from its sibling.
    inputs = json.loads(path.read_bytes())
    inputs["fact_paths"]["steady_supply"] = "BOOLEAN"
    path.write_text(json.dumps(inputs))
    target = path.parent / inputs["experience"]["original_path"]
    with closing(load_workbook(target)) as book:
        predicate = book["Rules"]["H2"]
        other = {"op": "eq", "path": "steady_supply", "value": False}
        predicate.value = json.dumps(
            {"op": "any", "args": [json.loads(predicate.value), {"op": "not", "arg": other}]}
        )
        book.save(target)


def lamp_conflict(site, tmp_path, native_bundle, release, name, *, signed=True):
    docs = _indicator(tmp_path, "slate", ABSENT)
    if signed:
        docs[0] = _trim(tmp_path, "Stop request", "Call lamp")
    original = read(release, *docs)
    [socket] = [f for f in original.facts if f.property == "socket"]
    [support] = socket.assertion_ids
    [fitted] = [
        b
        for b in original.source_blocks
        if b.locator.sheet == "trim" and b.locator.cells == ("B6",)
    ]
    [other] = [
        a
        for a in original.assertions
        if a.property == "Fitted" and fitted.block_id in a.source_block_ids
    ]
    projected = order_id("RULE-FACT", original.context.rule_scope, socket.fact_id)
    [supply] = [f for f in original.facts if f.property == "steady_supply"]
    supply_id = order_id("RULE-FACT", original.context.rule_scope, supply.fact_id)
    identifier = {
        "assertion": support,
        "fact": projected,
        "other": other.assertion_id,
        "block": fitted.block_id,
        "unused": supply_id,
        "nested": supply_id,
    }[name]

    def render(folder):
        path = render_lamp_demand(folder)
        if name == "nested":
            _nested_demand(path)
        return _rename_rule(path, identifier)

    knowledge = _rule(tmp_path, native_bundle, render)
    _, _, decision = run_sources(site, knowledge, docs)
    deny_signature(site, decision)
    repo = site.runner.repo
    rid = decision["decision_revision_id"]
    proof = repo.evidence(rid)
    assert proof.order.order_snapshot_id == original.order_snapshot_id
    [conflict] = [
        i
        for i in proof.plan.issues
        if i.code == "DEPENDENCY_CONFLICT" and i.resolution_target == "F-LAMP"
    ]
    assert conflict in repo.report(rid).issues
    assert {support, projected, identifier} <= set(conflict.evidence_ids)
    if name in {"unused", "nested"}:
        assert (set(supply.assertion_ids) <= set(conflict.evidence_ids)) == (name == "nested")
    return decision, conflict, identifier


def source_cells(decision, problem):
    return {
        (block["locator"]["sheet"], cell)
        for row in decision["residual_evidence"]
        for link in row["source_issues"]
        if link["issue_id"] == problem.issue_id
        for block in row["blocks"]
        if block["block_id"] in link["block_ids"]
        for cell in block["locator"]["cells"]
    }


@pytest.mark.parametrize(
    "name,signed,extra",
    [
        ("assertion", True, "ASSERTION"),
        ("fact", True, "RULE_FACT"),
        ("assertion", False, "ASSERTION"),
        ("other", True, None),
        ("block", True, None),
        ("unused", True, None),
        ("nested", True, "RULE_FACT"),
    ],
)
def test_only_real_condition_evidence_shares_a_rule_key(
    site, tmp_path, native_bundle, release, name, signed, extra
):
    decision, conflict, ident = lamp_conflict(
        site, tmp_path, native_bundle, release, name, signed=signed
    )
    cells = source_cells(decision, conflict)
    assert ("logic", "B4") in cells and ("trim", "B6") not in cells
    repo = site.runner.repo
    rid = decision["decision_revision_id"]
    revision, report = repo.revision(rid), repo.report(rid)
    path = tmp_path / "conflict.xlsx"
    _, evidence, issues, _, _ = produce(repo, revision, path)
    index = {row["evidence_key"]: row for row in evidence if row["evidence_key"]}
    [issue] = [i for i in issues if i["issue_id"] == conflict.issue_id]
    keys = issue["evidence_keys"].split()
    refs = [index[key] for key in keys]
    assert {r["record_id"] for r in refs} == set(conflict.evidence_ids)
    assert {r["entry_kind"] for r in refs if r["record_id"] == ident} == (
        {"RULE", extra} if extra else {"RULE"}
    )
    assert issue["link_count"] == len(set(keys)) == len(keys)
    assert len(keys) == len(conflict.evidence_ids) + bool(extra)
    if name in {"unused", "nested"}:
        assert {r["entry_kind"] for r in evidence if r["record_id"] == ident} == (
            {"RULE", "RULE_FACT"} if name == "nested" else {"RULE"}
        )
    if name == "fact":
        endpoint = job_for(site, decision)
        assert ExportWorker(repo, site.runner.store).run_once().status == "READY"
        downloaded = site.client.get(
            endpoint + "?download=true", headers=site.headers(role="viewer")
        )
        assert downloaded.status_code == 200 and downloaded.content == path.read_bytes()
        snap = resolve(repo, revision, report, "DRAFT", "CURRENT")
        old = Projection(snap, version="workbook-v4").build()
        [row] = [i for i in old.issues if i["issue_id"] == conflict.issue_id]
        assert row["link_count"] == len(conflict.evidence_ids)
        prior = tmp_path / "v4.xlsx"
        raw = package(old, physical(old))
        prior.write_bytes(raw)
        saved = receipt(snap, raw, prior.name)
        assert (
            verify_workbook(prior, revision, report, saved, repo=repo)["decision_revision_id"]
            == rid
        )
        assert prior.read_bytes() == raw


@pytest.mark.parametrize("duplicate", [False, True])
def test_unrepresentable_legacy_format_cannot_mask_changed_file(
    db, review_bundle, review_case, tmp_path, duplicate
):
    release = _rule(tmp_path, review_bundle, lambda f: indicator_rules(f, "F-LAMP", both=False))
    repo, revision = start_order(db, release, review_case("review-tag"))
    assert dict(revision.payload.selections) == {"F-TAG": "WAX.1"}
    report = repo.report(revision.decision_revision_id)
    path = tmp_path / "saved.xlsx"
    manifest = render_workbook(revision, report, path, repo=repo)

    def mutate(book):
        sheet = book.worksheets[0]
        if duplicate:
            flag = index_of(sheet, "selected")
            winner = next(r for r in range(6, sheet.max_row + 1) if sheet.cell(r, flag).value)
            sheet.append([c.value for c in sheet[winner]])
        else:
            sheet["A6"] = "UNRELATED"

    verify_mutation(
        (repo, revision, report, path, manifest),
        mutate,
        "MULTIPLE_CONFIGS_FOR_FUNCTION" if duplicate else "WORKBOOK_MISMATCH",
    )

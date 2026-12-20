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
from busconfig.persistence.records import Conflict
from busconfig.review.issue_references import IssueReferences, RuleKey
from busconfig.validation.constraints import OrderConstraints, RuleContext
from tests.integration.test_export_worker import job_for
from tests.integration.test_native_profiles import read
from tests.integration.test_native_profiles_http import deny_signature, run_sources
from tests.integration.test_negative_activation import (
    ABSENT,
    TAG,
    _indicator,
    _logic,
    _rule,
    _trim,
    render_lamp_demand,
)
from tests.integration.test_rule_references import _rename_rule, indicator_rules
from tests.integration.test_workbook_export import produce
from tests.integration.test_workbook_integrity import index_of, verify_mutation
from tests.review_cases import start_order


def _nested_demand(path, field="steady_supply", *, additional_rule=None):
    # Even a decisive first operand retains evidence from its sibling.
    inputs = json.loads(path.read_bytes())
    inputs["fact_paths"][field] = "BOOLEAN"
    path.write_text(json.dumps(inputs))
    target = path.parent / inputs["experience"]["original_path"]
    with closing(load_workbook(target)) as book:
        sheet = book["Rules"]
        if additional_rule:
            row = [c.value for c in sheet[2]]
            row[0], row[2] = "ALSO-LAMP", additional_rule
            row[11:13] = ("Indicator trial R2", "A slate socket also requires a lamp.")
            sheet.append(row)
        predicate = sheet["H2"]
        other = {"op": "eq", "path": field, "value": False}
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


@pytest.mark.parametrize("source", ["exclusion", "report", "second-rule"])
def test_ambiguous_operand_cannot_borrow_support_from_another_role(
    site, tmp_path, native_bundle, release, source
):
    docs = _indicator(tmp_path, "slate", ABSENT)
    docs[0] = _trim(tmp_path, "Stop request", "Call lamp")
    order = read(release, *docs)
    # B7 supports this conflict. B6 supports an unrelated exclusion, but
    # its assertion ID might independently name a second active rule.
    cell = "B7" if source == "exclusion" else "B6"
    [block] = [
        b for b in order.source_blocks if b.locator.sheet == "trim" and b.locator.cells == (cell,)
    ]
    [assertion] = [a for a in order.assertions if block.block_id in a.source_block_ids]
    support = assertion.assertion_id
    fields = [f for f in order.facts if f.property == "Fitted"]
    assert len(fields) == 4
    [field] = [f for f in fields if support in f.assertion_ids]
    key = order_id("RULE-FACT", order.context.rule_scope, field.fact_id)

    def render(folder):
        path = render_lamp_demand(folder)
        second = support if source == "second-rule" else None
        _nested_demand(path, "Fitted", additional_rule=second)
        return _rename_rule(path, key)

    knowledge = _rule(tmp_path, native_bundle, render)
    context = RuleContext(order, knowledge)
    assert {f.property for f in context.facts.facts} == {"socket"}
    effects = context.evaluate({}).effects
    assert len(effects) == (2 if source == "second-rule" else 1)
    assert all({key, support}.isdisjoint(e.evidence_ids) for e in effects)
    _, _, view = run_sources(site, knowledge, docs)
    deny_signature(site, view)
    repo = site.runner.repo
    rid = view["decision_revision_id"]
    report = repo.report(rid)
    [conflict] = [
        i
        for i in report.issues
        if i.code == "DEPENDENCY_CONFLICT" and i.resolution_target == "F-LAMP"
    ]
    assert key in conflict.evidence_ids and support in report.evidence_ids
    assert (support in conflict.evidence_ids) == (source != "report")
    cells = source_cells(view, conflict)
    assert ("logic", "B4") in cells and ("trim", "B7") in cells and ("trim", "B6") not in cells
    _, evidence, issues, _, _ = produce(repo, repo.revision(rid), tmp_path / "ambiguous.xlsx")
    assert [r["entry_kind"] for r in evidence if r["record_id"] == key] == ["RULE"]
    [issue] = [i for i in issues if i["issue_id"] == conflict.issue_id]
    refs = set(issue["evidence_keys"].split())
    assert len(refs) == issue["link_count"] == len(conflict.evidence_ids)
    linked = {r["record_id"]: r["entry_kind"] for r in evidence if r["evidence_key"] in refs}
    assert set(linked) == set(conflict.evidence_ids)
    assert linked[key] == "RULE"
    assert linked.get(support) == {"exclusion": "ASSERTION", "second-rule": "RULE"}.get(source)


def test_unambiguous_operand_still_requires_an_eligible_owner(tmp_path, native_bundle, release):
    docs = [
        _trim(tmp_path, "Stop request", "Call lamp"),
        _logic(
            tmp_path,
            [
                (
                    "Route tag",
                    "F-TAG",
                    "MICA-TAG",
                    TAG + "\nSET socket = slate\nSET count_once = TRUE",
                ),
                ("Call lamp", "F-LAMP", "MICA-LIGHT", "SET steady_supply = TRUE\n" + ABSENT),
            ],
        ),
    ]
    order = read(release, *docs)
    [field] = [f for f in order.facts if f.property == "count_once"]
    [owner] = [i.function_id for i in order.instances if i.instance_id == field.subject_id]
    assert owner == "F-TAG"  # Only F-CALL can supply count_once.
    [support] = field.assertion_ids
    key = order_id("RULE-FACT", order.context.rule_scope, field.fact_id)

    def render(folder):
        path = render_lamp_demand(folder)
        _nested_demand(path, "count_once", additional_rule=support)
        return _rename_rule(path, key)

    knowledge = _rule(tmp_path, native_bundle, render)
    state = OrderConstraints(order, knowledge).branch({})
    assert len(state.rules.effects) == 2
    assert all({key, support}.isdisjoint(e.evidence_ids) for e in state.rules.effects)
    [conflict] = [i for i in state.issues if i.code == "DEPENDENCY_CONFLICT"]
    refs = IssueReferences(order, knowledge).resolve(conflict)
    assert {RuleKey(key), RuleKey(support)} <= set(refs)
    assert {key, support}.isdisjoint(refs)


@pytest.mark.parametrize("has_issue", [True, False])
def test_partial_report_preserves_real_issue_support_and_old_receipt(
    db, tmp_path, native_bundle, has_issue
):
    docs = _indicator(tmp_path, "slate", ABSENT if has_issue else "")
    if has_issue:
        docs[0] = _trim(tmp_path, "Stop request", "Call lamp")
    knowledge = _rule(tmp_path, native_bundle, render_lamp_demand)
    order = read(knowledge, *docs)
    [rule] = knowledge.contents.rules.rules
    [socket] = [f for f in order.facts if f.property == "socket"]
    key = order_id("RULE-FACT", order.context.rule_scope, socket.fact_id)
    repo, revision = start_order(db, knowledge, order)
    current = repo.report(revision.decision_revision_id)
    group = {key, *socket.assertion_ids, rule.source_block_id}
    assert group <= set(current.evidence_ids)
    assert any(group <= set(i.evidence_ids) for i in current.issues) == has_issue

    report = repo.attach_report(
        "DRAFT",
        current.model_copy(
            update={
                "report_id": "partial-summary",
                "report_hash": None,
                "approval_eligible": False,
                "evidence_ids": tuple(k for k in current.evidence_ids if k != rule.source_block_id),
            }
        ),
    )
    snap = resolve(repo, revision, report, "DRAFT", "CURRENT")
    old = Projection(snap, version="workbook-v4").build()
    path = tmp_path / "old.xlsx"
    raw = package(old, physical(old))
    path.write_bytes(raw)
    saved = receipt(snap, raw, path.name)
    checked = verify_workbook(path, revision, report, saved, repo=repo)
    assert checked["validation_hash"] == report.report_hash
    assert path.read_bytes() == raw
    if has_issue:
        _, rows, issues, _, _ = produce(repo, revision, tmp_path / "new.xlsx")
        [fact] = [r for r in rows if r["record_id"] == key and r["entry_kind"] == "RULE_FACT"]
        [row] = [i for i in issues if i["code"] == "DEPENDENCY_CONFLICT"]
        assert fact["evidence_key"] in row["evidence_keys"].split()
    else:
        # The reference exists only in an incomplete summary. An exact
        # earlier file is readable, but v5 cannot manufacture the link.
        new = tmp_path / "new.xlsx"
        with pytest.raises(Conflict, match="UNKNOWN_EVIDENCE"):
            render_workbook(revision, report, new, repo=repo)
        assert not new.exists()

    def alter(book):
        book.worksheets[0]["A6"] = "UNRELATED"

    verify_mutation((repo, revision, report, path, saved), alter, "WORKBOOK_MISMATCH")


@pytest.mark.parametrize("duplicate", [False, True])
def test_missing_fact_in_summary_cannot_change_file_diagnostic(
    db, tmp_path, native_bundle, duplicate
):
    docs = _indicator(tmp_path, "slate", ABSENT)
    docs[0] = _trim(tmp_path, "Stop request", "Call lamp")
    knowledge = _rule(tmp_path, native_bundle, render_lamp_demand)
    order = read(knowledge, *docs)
    [socket] = [f for f in order.facts if f.property == "socket"]
    key = order_id("RULE-FACT", order.context.rule_scope, socket.fact_id)
    repo, revision = start_order(db, knowledge, order)
    current = repo.report(revision.decision_revision_id)
    assert key in current.evidence_ids and any(key in i.evidence_ids for i in current.issues)
    report = repo.attach_report(
        "DRAFT",
        current.model_copy(
            update={
                "report_id": "missing-projected-fact",
                "report_hash": None,
                "approval_eligible": False,
                "evidence_ids": tuple(k for k in current.evidence_ids if k != key),
            }
        ),
    )
    path = tmp_path / "issue-only.xlsx"
    saved = render_workbook(revision, report, path, repo=repo)
    checked = verify_workbook(path, revision, report, saved, repo=repo)
    assert checked["validation_hash"] == report.report_hash

    def alter(book):
        sheet = book.worksheets[0]
        if duplicate:
            sheet.cell(6, index_of(sheet, "selected"), True)
            sheet.append([cell.value for cell in sheet[6]])
        else:
            sheet["A6"] = "UNRELATED"

    verify_mutation(
        (repo, revision, report, path, saved),
        alter,
        "MULTIPLE_CONFIGS_FOR_FUNCTION" if duplicate else "WORKBOOK_MISMATCH",
    )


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

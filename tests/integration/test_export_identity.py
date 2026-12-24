"""Reopen native decisions whose rule context is absent or evidence IDs overlap."""

import json
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO

import pytest

from busconfig.api.knowledge import _compile
from busconfig.domain.contracts import ExportManifest
from busconfig.export.integrity import package, reopen
from busconfig.export.report import Projection
from busconfig.export.snapshot import Snapshot
from busconfig.export.text import physical
from busconfig.export.workbook import verify_workbook
from busconfig.export.worker import ExportWorker
from busconfig.orders.native import load_native_order
from busconfig.persistence.artifacts import DecisionArtifacts
from busconfig.persistence.evidence import RevisionEvidence, input_snapshot
from busconfig.persistence.exports import ExportRequest
from busconfig.persistence.records import Conflict, Event, Mutation, OrderState
from busconfig.pipeline import run_pipeline
from tests.http_cases import knowledge_files, start
from tests.integration.test_export_api import approve_request
from tests.integration.test_export_worker import job_for
from tests.integration.test_workbook_export import read_tables

OVERLAPS = [
    ("F-LEVEL", "FUNCTION"),
    ("LEVEL-A.1", "DEFINITION"),
    ("MICA-ALIAS-SHELF-logic.1", "MAPPING_POLICY"),
]


def compiled_with_document(bundle, identifier, *, same_template_id=False):
    files = dict(part for _, part in knowledge_files(bundle))
    metadata = json.loads(files["knowledge-inputs.json"])
    source = metadata["compositions"]
    source["document_id"] = identifier
    if same_template_id:
        path = source["original_path"]
        files[path] = files[path].replace(
            b"template_revision_id: RELAY.1", f"template_revision_id: {identifier}".encode()
        )
        source["byte_hash"] = "sha256:" + sha256(files[path]).hexdigest()
    files["knowledge-inputs.json"] = json.dumps(metadata).encode()
    compiled, _ = _compile(files)
    return compiled.validated_snapshot()


def native_draft(order, release):
    """A fixed event makes the projection reproducible without a database clock."""
    source = input_snapshot("LOCAL", 2, order)
    draft = run_pipeline(order, release, input_generation=2, decision_revision_id="LOCAL-R2")
    decision = draft.decision
    report = draft.validation
    evidence = RevisionEvidence.from_draft(draft)
    evidence.check(source, decision, release)
    command = Mutation(
        order_id=source.order_id,
        actor="worker",
        action="RUN",
        key="native",
        expected_generation=source.input_generation,
        expected_revision_id=None,
        reason="Read the native order",
        inputs={"knowledge": release.snapshot_id},
    )
    event = Event(1, command, 2, decision.decision_revision_id, datetime(2026, 1, 1, tzinfo=UTC))
    artifacts = DecisionArtifacts(
        state=OrderState(source.order_id, 2, decision.decision_revision_id, None),
        decision=decision,
        report=report,
        source=source,
        evidence=evidence,
        knowledge=release,
        event=event,
        approval=None,
        current_approval=None,
        latest_report_hash=report.report_hash,
        signed_manual_mismatch=False,
    )
    request = ExportRequest(
        expected_generation=2,
        payload_hash=decision.payload_hash,
        validation_hash=report.report_hash,
        kind="DRAFT",
    )
    return Snapshot(artifacts, request, None, None)


def reopened_draft(snapshot):
    view = Projection(snapshot).build()
    matrices = physical(view)
    data = package(view, matrices)
    assert reopen(data, data, view, matrices)["label"] == "DRAFT — UNRESOLVED"
    return read_tables(BytesIO(data), "DRAFT — UNRESOLVED", snapshot.artifacts.decision)


def assert_missing_context(tables):
    _, evidence, issues, _, metadata = tables
    by_key = {row["key"]: row for row in metadata}
    for key in ("rule_scope", "rule_as_of"):
        assert by_key[key]["value"] is None
        assert by_key[key]["description"] == "未提供"
    assert by_key["approval_eligible"]["value"] is False
    assert not any(row["section"] == "Approval" for row in metadata)
    assert {"MISSING_RULE_CONTEXT", "UNVERIFIED_ORDER_SCOPE"} <= {
        row["code"] for row in issues if row["severity"] == "BLOCKING"
    }
    [missing] = [row for row in issues if row["code"] == "MISSING_RULE_CONTEXT"]
    assert missing["function_id"] is None
    assert set(missing["evidence_keys"].split()) == {
        row["evidence_key"] for row in evidence if row["entry_kind"] == "RULE"
    }


def test_native_draft_preserves_absent_context(load_case, release):
    order = load_case("complete")
    context = order.context.model_copy(update={"rule_scope": None, "rule_as_of": None})
    snapshot = native_draft(order.model_copy(update={"context": context}), release)
    assert not snapshot.artifacts.report.approval_eligible
    assert_missing_context(reopened_draft(snapshot))


def assert_distinct_links(tables, identifier, kind):
    results, evidence, issues, coverage, metadata = tables
    assert not issues
    index = {r["evidence_key"]: r for r in evidence if r["evidence_key"]}
    assert len(index) == sum(bool(r["evidence_key"]) for r in evidence)
    matching = [r for r in index.values() if r["record_id"] == identifier]
    assert sorted(r["entry_kind"] for r in matching) == sorted([kind, "KNOWLEDGE"])
    [document] = [r for r in matching if r["entry_kind"] == "KNOWLEDGE"]
    assert document["document_id"] == identifier
    assert any(r["key"] == "document_id" and r["value"] == identifier for r in metadata)
    for row in results:
        [definition] = [
            index[key]
            for key in row["evidence_keys"].split()
            if index[key]["entry_kind"] == "DEFINITION"
        ]
        assert definition["record_id"] == row["config_revision_id"]
    for row in results + evidence + coverage:
        for column in ("evidence_keys", "demand_keys"):
            assert document["evidence_key"] not in (row.get(column) or "").split()


@pytest.mark.parametrize("identifier, kind", OVERLAPS)
def test_native_draft_preserves_distinct_ids(native_bundle, identifier, kind):
    release = compiled_with_document(native_bundle, identifier)
    order = load_native_order(native_bundle / "orders" / "complete", release)
    snapshot = native_draft(order, release)
    assert snapshot.artifacts.report.approval_eligible
    assert_distinct_links(reopened_draft(snapshot), identifier, kind)


def queued_tables(site, summary, kind):
    repo = site.runner.repo
    endpoint = job_for(site, summary, kind=kind, key=f"export-{kind}")
    result = ExportWorker(repo, site.runner.store).run_once()
    assert result.status == "READY", result.error_code
    item = site.get(endpoint, role="viewer")
    manifest = ExportManifest.model_validate(item["manifest"])
    assert manifest.label == kind
    assert manifest.payload_hash == summary["payload_hash"]
    assert manifest.validation_hash == summary["validation_hash"]
    decision = repo.revision(summary["decision_revision_id"])
    report = repo.report(decision.decision_revision_id)
    path = site.runner.store.path(manifest.file_hash)
    verified = verify_workbook(path, decision, report, manifest, repo=repo)
    expected = "APPROVED" if kind == "APPROVED" else "DRAFT — UNRESOLVED"
    assert verified["label"] == expected
    download = site.client.get(endpoint + "?download=true", headers=site.headers(role="viewer"))
    assert download.status_code == 200 and download.content == path.read_bytes()
    return read_tables(BytesIO(download.content), expected, decision)


@pytest.mark.parametrize("identifier, kind", OVERLAPS)
def test_queued_draft_and_approved_preserve_distinct_ids(site, native_bundle, identifier, kind):
    release = compiled_with_document(native_bundle, identifier)
    summary = start(site, release, native_bundle, "complete")
    assert summary["can_approve"] and summary["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    draft = queued_tables(site, summary, "DRAFT")
    assert_distinct_links(draft, identifier, kind)
    assert not site.get("/orders/TRIAL")["current_approval"]
    approval = approve_request(site, summary)
    signed = queued_tables(site, summary, "APPROVED")
    assert_distinct_links(signed, identifier, kind)
    assert draft[:4] == signed[:4]
    metadata = {row["key"]: row["value"] for row in signed[-1]}
    assert metadata["signed_payload_hash"] == approval["payload_hash"]
    assert metadata["signed_validation_hash"] == approval["validation_hash"]


@pytest.mark.parametrize("identifier, kind", [("F-LEVEL", "FUNCTION"), ("SEND.1", "DEFINITION")])
def test_template_name_does_not_steal_a_function_or_selected_definition(
    native_bundle, identifier, kind
):
    release = compiled_with_document(native_bundle, identifier, same_template_id=True)
    order = load_native_order(native_bundle / "orders" / "M40-r1", release)
    snapshot = native_draft(order, release)
    results, evidence, issues, coverage, _ = reopened_draft(snapshot)
    index = {r["evidence_key"]: r for r in evidence if r["evidence_key"]}
    matches = {k: r["entry_kind"] for k, r in index.items() if r["record_id"] == identifier}
    assert sorted(matches.values()) == sorted(["KNOWLEDGE", "COMPOSITION", kind])

    def links(row, field="evidence_keys"):
        return [matches[key] for key in (row[field] or "").split() if key in matches]

    [allocation] = [r for r in coverage if r["entry_kind"] == "ORIGINAL"]
    assert links(allocation) == ["COMPOSITION"]
    assert links(next(r for r in evidence if r["entry_kind"] == "OBLIGATION")) == ["COMPOSITION"]
    [selected] = [r for r in results if r["config_revision_id"] == "SEND.1"]
    assert selected["selected"] and links(selected) == (
        ["DEFINITION"] if kind == "DEFINITION" else []
    )
    [unresolved] = [r for r in issues if r["resolution_target"] == "F-LEVEL"]
    assert links(unresolved) == (["FUNCTION"] if kind == "FUNCTION" else [])
    assert unresolved["function_id"] == "F-LEVEL"


def test_export_still_rejects_duplicate_records_and_unknown_references(load_case, release):
    view = Projection(native_draft(load_case("complete"), release))
    with pytest.raises(Conflict, match="DUPLICATE_EVIDENCE"):
        view.ev.add("DEFINITION", "LEVEL-A.1")
    with pytest.raises(Conflict, match="UNKNOWN_EVIDENCE"):
        view.ev.references(["unregistered"])


@pytest.mark.parametrize(
    "name, kind",
    [("complete", "ASSERTION"), ("M40-r1", "ASSERTION"), ("M40-r1", "CHECK"), ("M40-r1", "FACT")],
)
def test_shared_template_uses_only_its_pinned_operands(
    native_bundle, load_case, release, name, kind
):
    base = load_case(name)
    if kind == "CHECK":
        original = native_draft(base, release)
        [identifier] = [
            check.check_id
            for check in original.artifacts.report.checks
            if check.operands and check.operands.target == "count_once"
        ]
    elif kind == "FACT":
        [identifier] = [f.fact_id for f in base.facts if f.property == "count_once"]
    else:
        identifier = base.requirements[0].source_assertion_ids[0]

    changed = compiled_with_document(native_bundle, identifier, same_template_id=True)
    order = load_native_order(native_bundle / "orders" / name, changed)
    snapshot = native_draft(order, changed)
    results, evidence, _, coverage, _ = reopened_draft(snapshot)
    matches = {r["evidence_key"]: r["entry_kind"] for r in evidence if r["record_id"] == identifier}
    assert sorted(matches.values()) == sorted(["KNOWLEDGE", "COMPOSITION", kind])

    def citations(row):
        return {matches[key] for key in (row["evidence_keys"] or "").split() if key in matches}

    [original] = [row for row in coverage if row["entry_kind"] == "ORIGINAL"]
    if name == "complete":
        assert citations(original) == {"ASSERTION"}
        assert not any("COMPOSITION" in citations(r) for r in evidence)
        return
    expected = {"COMPOSITION", "ASSERTION"} if kind == "ASSERTION" else {"COMPOSITION"}
    witnesses = [
        row
        for row in evidence
        if row["entry_kind"] in {"COVERAGE", "OBLIGATION"}
        or row["entry_kind"] == "CHECK"
        and row["method"] == "EVENT_TRACE"
    ]
    assert witnesses and all(citations(r) == expected for r in witnesses)
    if kind == "CHECK":
        assert (
            original["requirement_id"]
            in next(
                c for c in snapshot.artifacts.report.checks if c.check_id == identifier
            ).requirement_ids
        )
        assert citations(original) == {"CHECK", "COMPOSITION"}
    else:
        assert citations(original) == expected
    if kind == "CHECK":
        [chosen] = [row for row in results if row["config_revision_id"] == "SEND.1"]
        assert citations(chosen) == {"CHECK"}
        assert all("CHECK" not in citations(r) for r in evidence if r["entry_kind"] == "CHECK")
    if kind == "FACT":
        checks = [
            row
            for row in evidence
            if row["entry_kind"] == "CHECK" and row["target"] == "count_once"
        ]
        assert checks and all(citations(row) == {"FACT"} for row in checks)

"""Native input generations remain authoritative after installing the web workflow."""

import json
from datetime import date
from io import BytesIO

import pytest
from openpyxl import load_workbook

from busconfig.domain.contracts import InputDomain
from busconfig.domain.serialization import canonical_hash
from busconfig.persistence.evidence import input_snapshot
from busconfig.persistence.records import Mutation
from busconfig.pipeline import run_pipeline
from busconfig.review.service import approve_decision
from tests.http_cases import upload_items
from tests.integration.test_export_identity import assert_missing_context, queued_tables
from tests.integration.test_resume_clarification import offline
from tests.integration.test_review_approval import request
from tests.integration.test_review_evidence import manual_case
from tests.review_cases import start_order

ORDER = "/orders/DRAFT"


def restore(site, review_bundle, name):
    repo = site.runner.repo
    item = repo.snapshot("DRAFT", repo.state("DRAFT").input_generation)
    for doc in item.documents:
        data = (review_bundle / "orders" / name / doc.original_path).read_bytes()
        assert site.runner.store.put(data) == doc.byte_hash


def native_update(site, release, review_bundle, name, before, after):
    repo = site.runner.repo
    repo.install(release)
    repo.create(input_snapshot("DRAFT", 0, before), "editor", "native")
    change = Mutation(
        order_id="DRAFT",
        actor="editor",
        key="context",
        action="CONTEXT",
        expected_revision_id=None,
        expected_generation=0,
        reason="Revised order context",
        inputs={"signal_ids": after.context.signal_ids, "rule_scope": after.context.rule_scope},
    )
    item = input_snapshot("DRAFT", 1, after)
    repo.advance(change, item)
    restore(site, review_bundle, name)
    return item


def associate_and_run(site, release, item):
    generation = item.input_generation
    gen = dict(
        expected_generation=generation,
        expected_decision_revision_id=None,
        knowledge_snapshot_id=release.snapshot_id,
    )
    change = site.post(ORDER + "/context", "bind", {**gen, "reason": "Associate library only"})
    assert change["input_generation"] == generation + 1
    assert canonical_hash(site.runner.repo.snapshot("DRAFT", generation)) == canonical_hash(item)
    run = site.post(ORDER + "/runs", "run", {**gen, "expected_generation": generation + 1}, 202)
    result = site.drain(run["run_id"])
    assert result["result_revision_id"] and result["error_code"] is None, result["status"]
    return result["result_revision_id"]


@pytest.mark.parametrize("add", [True, False], ids=["added", "removed"])
def test_signal_inventory_tracks_latest_input(site, release, review_case, review_bundle, add):
    raw = review_case("review-manual")
    active = manual_case(review_case, review_bundle)
    before, after = (raw, active) if add else (active, raw)
    item = native_update(site, release, review_bundle, "review-manual", before, after)
    original = site.get(ORDER)
    rev = associate_and_run(site, release, item)
    order = site.runner.repo.evidence(rev).order
    assert original["signal_ids"] == list(after.context.signal_ids)
    assert order.context.signal_ids == after.context.signal_ids
    receipt = site.get(ORDER + "/imports/IN-2")
    assert receipt["requirement_count"] == len(order.requirements) == (2 if add else 1)
    assert order.requirements == after.requirements


@pytest.mark.parametrize(
    "update",
    [
        {"rule_scope": "unreviewed"},
        {"rule_as_of": date(2025, 1, 1)},
        {"rule_scope": None, "rule_as_of": None},
    ],
    ids=["scope", "date", "unspecified"],
)
def test_association_cannot_make_unverified_inputs_approvable(
    site, release, review_case, review_bundle, update
):
    before = review_case("complete")
    context = before.context.model_copy(update=update)
    after = before.model_copy(update={"context": context})
    item = native_update(site, release, review_bundle, "complete", before, after)
    draft = run_pipeline(after, release, decision_revision_id="BEFORE", input_generation=1)
    assert not draft.validation.approval_eligible
    assert "UNVERIFIED_ORDER_SCOPE" in {i.code for i in draft.validation.issues}
    rev = associate_and_run(site, release, item)
    summary = site.get("/decisions/" + rev)
    assert not summary["can_approve"]
    assert "UNVERIFIED_ORDER_SCOPE" in {i["code"] for i in summary["report"]["issues"]}
    assert site.runner.repo.evidence(rev).order.context == context
    if context.rule_as_of is None:
        assert_missing_context(queued_tables(site, summary, "DRAFT"))
        assert site.get("/decisions/" + rev)["can_approve"] is False
        assert site.runner.repo.evidence(rev).order.context == context
    body = dict(
        reason="Attempt approval",
        expected_generation=2,
        payload_hash=summary["payload_hash"],
        validation_hash=summary["validation_hash"],
    )
    denial = site.post(f"/decisions/{rev}/approvals", "sign", body, 409)
    assert denial["code"] == "APPROVAL_BLOCKED"
    assert not site.get(ORDER)["current_approval"]


def test_replacement_and_rebind_keep_material_context(site, release, review_case, review_bundle):
    before = review_case("review-manual")
    baseline = input_snapshot("REFERENCE", 0, review_case("E01"))
    update = dict(
        signal_ids=("LAMP",),
        rule_scope="unreviewed",
        language_profile=None,
        behavior_domain=InputDomain(values={"LAMP": (False, True)}),
        baselines=(baseline,),
    )
    after = before.model_copy(update={"context": before.context.model_copy(update=update)})
    native_update(site, release, review_bundle, "review-manual", before, after)
    form = upload_items(review_bundle, "complete", generation=1)
    meta = json.loads(form["data"]["metadata"])
    form["data"]["metadata"] = json.dumps({**meta, "replace_all": True})
    site.request("POST", ORDER + "/documents", 201, key="new", **form)
    repo = site.runner.repo
    item = repo.snapshot("DRAFT", 2)
    assert item.snapshot_id != before.order_snapshot_id
    assert item.context["signal_ids"] == ("LAMP",)
    assert item.context["link_policy"] == "order-link-v11"
    rev = associate_and_run(site, release, item)
    context = repo.evidence(rev).order.context
    for key, value in update.items():
        assert getattr(context, key) == value
    assert context.order_snapshot_id == item.snapshot_id
    assert context.catalog_function_ids == release.function_ids
    assert context.link_policy == "order-link-v11"
    assert not site.get("/decisions/" + rev)["can_approve"]


def custom_upload(site, release, review_case, review_bundle):
    before = review_case("review-manual")
    context = before.context.model_copy(update={"language_profile": None})
    after = before.model_copy(update={"context": context})
    native_update(site, release, review_bundle, "review-manual", before, after)
    form = upload_items(review_bundle, "complete", generation=1)
    meta = json.loads(form["data"]["metadata"])
    form["data"]["metadata"] = json.dumps({**meta, "replace_all": True})
    path = ORDER + "/documents"
    site.request("POST", path, 201, key="full", **form)
    repo = site.runner.repo
    original = repo.snapshot("DRAFT", 2)
    assert original.context["link_policy"] == "order-link-v11"
    return original


@pytest.mark.parametrize("change", ["aliases", "reader"])
def test_custom_mica_review_checks_the_original_reader_and_registry(
    site, release, review_case, review_bundle, monkeypatch, change
):
    from contextlib import nullcontext

    from tests.integration.test_reader_upgrade import prior_reader
    from tests.integration.test_review_source_context import changed_registry

    repo = site.runner.repo
    with prior_reader(monkeypatch) if change == "reader" else nullcontext():
        item = custom_upload(site, release, review_case, review_bundle)
        revision = associate_and_run(site, release, item)
        path = "/decisions/" + revision
        assert site.get(path)["source_problem"] is None
        original = repo.snapshot("DRAFT", 3)
        events = repo.events("DRAFT")

    answer = dict(
        kind="demand",
        function_id="F-BEACON",
        required=False,
        expected_generation=3,
        expected_decision_revision_id=revision,
        basis="Synthetic inventory",
        reason="Confirm the recorded absence",
    )
    issue = "WORKBOOK_READER_CHANGED" if change == "reader" else "UNSUPPORTED_ORDER_CONTEXT"
    with changed_registry(monkeypatch) if change == "aliases" else nullcontext():
        result = site.post(ORDER + "/clarifications", "check", answer, 409)
        assert result["code"] == issue
        assert site.get(path)["source_problem"] == issue
        assert site.get(path + "/functions/F-BEACON")["review_problem"] == issue
        assert repo.events("DRAFT") == events
        assert repo.state("DRAFT").input_generation == 3

        form = upload_items(review_bundle, "complete", generation=3, revision=revision)
        meta = json.loads(form["data"]["metadata"])
        form["data"]["metadata"] = json.dumps({**meta, "replace_all": True})
        uploaded = site.request("POST", ORDER + "/documents", 201, key="refresh", **form)
        assert uploaded["input_generation"] == 4
        run = site.post(
            ORDER + "/runs",
            "rerun",
            dict(
                expected_generation=4,
                expected_decision_revision_id=revision,
                knowledge_snapshot_id=release.snapshot_id,
            ),
            202,
        )
        fresh = site.drain(run["run_id"])["result_revision_id"]
        assert fresh and fresh != revision
        view = site.get("/decisions/" + fresh)
        assert view["source_problem"] is None and not view["can_approve"]
        assert repo.snapshot("DRAFT", 3) == original
        answer.update(expected_generation=4, expected_decision_revision_id=fresh)
        assert site.post(ORDER + "/clarifications", "check", answer)["input_generation"] == 5


def test_custom_partial_upload_replays_the_old_catalog_and_registry(
    site, release, review_case, review_bundle, monkeypatch
):
    from tests.integration.test_review_source_context import changed_registry

    original = custom_upload(site, release, review_case, review_bundle)
    path = ORDER + "/documents"
    repo = site.runner.repo
    partial = upload_items(review_bundle, "complete", generation=2)
    partial["files"] = [f for f in partial["files"] if f[0] == "logic"]
    meta = json.loads(partial["data"]["metadata"])
    del meta["revisions"]["trim"]
    partial["data"]["metadata"] = json.dumps(meta)
    with changed_registry(monkeypatch):
        denied = site.request("POST", path, 409, key="try", **partial)
        assert denied["code"] == "UNSUPPORTED_ORDER_CONTEXT"
    retry = site.request("POST", path, 409, key="try", **partial)
    assert retry["code"] == "UNCHANGED_INPUT"
    assert repo.state("DRAFT").input_generation == 2
    assert repo.snapshot("DRAFT", 2) == original

    [(role, (label, data))] = partial["files"]
    book = load_workbook(BytesIO(data))
    book["logic"]["B4"] = "Check the controller against the signed drawing."
    output = BytesIO()
    book.save(output)
    book.close()
    partial["files"] = [(role, (label, output.getvalue()))]
    result = site.request("POST", path, 201, key="changed", **partial)
    assert result["input_generation"] == 3
    assert site.request("POST", path, 201, key="changed", **partial) == result
    fresh = repo.snapshot("DRAFT", 3)
    assert {d.role for d in fresh.documents} == {"logic", "trim"}
    trim = next(d for d in original.documents if d.role == "trim")
    assert trim in fresh.documents
    assert fresh.context["link_policy"] == "order-link-v11"
    assert repo.snapshot("DRAFT", 2) == original


@pytest.mark.parametrize("pending", [False, True], ids=["approved", "pending"])
def test_native_decision_pin_prevents_destructive_noop(
    db, site, release, review_case, review_bundle, monkeypatch, pending
):
    name = "review-missing" if pending else "complete"
    repo, base = start_order(db, release, review_case(name))
    restore(site, review_bundle, name)
    rev = base.decision_revision_id
    if pending:
        details = site.get(f"/decisions/{rev}/functions/F-TAG")
        field = next(f for f in details["facts"] if f["property"] == "Socket")
        correction = dict(
            kind="fact",
            fact_id=field["fact_id"],
            value="slate",
            basis="Documented label",
            reason="Verified fitting",
            expected_generation=0,
            expected_decision_revision_id=rev,
        )
        with monkeypatch.context() as patch:
            patch.setattr("busconfig.review.service.run_pipeline", offline)
            saved = site.post(ORDER + "/clarifications", "lost", correction, 503)
            assert saved["code"] == "STORAGE_UNAVAILABLE"
    else:
        approval = approve_decision(request(repo, base), repo)
    events = repo.events("DRAFT")
    state = site.get(ORDER)
    for role in ("editor", "reviewer"):
        page = site.client.get("/app/orders/DRAFT/sources", headers=site.headers(role=role))
        assert page.status_code == 200
        assert ("原件齐全后可重新运行" in page.text) == (not pending)
        if pending:
            assert "请由提交更正的审核员继续校验" in page.text
    expected = dict(expected_generation=int(pending), expected_decision_revision_id=rev)
    command = dict(**expected, knowledge_snapshot_id=release.snapshot_id, reason="Same release")
    assert site.post(ORDER + "/context", "same", command, 409)["code"] == "UNCHANGED_INPUT"
    assert site.get(ORDER) == state
    assert state["knowledge_snapshot_id"] == release.snapshot_id and state["import_id"] is None
    assert repo.events("DRAFT") == events
    if pending:
        key = state["pending_clarification"]["resume_key"]
        resumed = site.post(ORDER + "/clarifications/resume", key, expected)
        assert resumed["decision_revision_id"] != rev
    else:
        assert repo.current_approval("DRAFT") == approval


@pytest.mark.parametrize("failure", ["registry", "missing-pin", "invalid-context", "other-reader"])
def test_library_only_change_cannot_replace_unreplayable_evidence(
    site, release, review_case, review_bundle, failure
):
    order = review_case("complete")
    if failure == "registry":
        registry = order.registry
        first, *rest = registry.aliases
        alias = first.model_copy(update={"reviewer": "another-reviewer"})
        different = registry.model_copy(update={"aliases": (alias, *rest)})
        order = order.model_copy(update={"registry": different})
        draft = run_pipeline(order, release, decision_revision_id="BEFORE")
        assert "UNVERIFIED_ORDER_SCOPE" in {i.code for i in draft.validation.issues}
    item = input_snapshot("DRAFT", 0, order)
    if failure != "registry":
        context = dict(item.context)
        if failure == "other-reader":
            context["link_policy"] = "order-link-v11"
        else:
            context.pop("linked_order_v1" if failure == "missing-pin" else "rule_as_of")
        item = item.model_copy(update={"context": context})
    repo = site.runner.repo
    repo.install(release)
    repo.create(item, "initial", "create")
    restore(site, review_bundle, "complete")
    before = repo.events("DRAFT")
    command = dict(
        expected_generation=0,
        expected_decision_revision_id=None,
        knowledge_snapshot_id=release.snapshot_id,
        reason="Only associate knowledge",
    )
    result = site.post(ORDER + "/context", "bind", command, 409)
    assert result["code"] == (
        "WORKBOOK_READER_CHANGED" if failure == "other-reader" else "UNSUPPORTED_ORDER_CONTEXT"
    )
    assert repo.events("DRAFT") == before
    assert repo.state("DRAFT").input_generation == 0

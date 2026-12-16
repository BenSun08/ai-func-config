"""An old interpretation belongs to the input generation, even without a working draft."""

import json
from contextlib import contextmanager
from pathlib import Path

import pytest

from busconfig.domain import order_sources
from busconfig.orders import linker
from busconfig.validation import order as validator
from tests.integration.test_export_api import approve_request
from tests.integration.test_native_profiles import PINS, workbook
from tests.integration.test_native_profiles_http import run_sources, scoped_trial
from tests.integration.test_resume_clarification import offline
from tests.integration.test_source_behavior_http import BASE, SIGNALS

_MODE = "\nSET connection_mode = HARDWIRED"
_RESETS = (
    "\nWHEN POWER = TRUE THEN SET LAMP = TRUE RESET WHEN BUTTON = FALSE"
    "\n当 POWER = 真 则 设置 LAMP = 真 复位 当 非(BUTTON = 真)"
)


@contextmanager
def _old_reader(monkeypatch):
    with monkeypatch.context() as old:
        for module in (linker, order_sources, validator):
            old.setattr(module, "link_policy", lambda order, registry=None: None)
        yield


def _logic(folder, extra=""):
    return workbook(
        folder,
        "logic",
        {"Item": "Shelf light", "Control description": BASE + extra, "Reset on CLEAR": None},
        version="v1",
    )


def _pins(folder):
    return workbook(
        folder,
        "pins",
        {
            "Device": "Shelf dial",
            "Current connection": "DIAL-A",
            "Loom note": "Reed collar",
            "Prior order connection": "/",
            "Planned use": "spare",
        },
        version="v1",
    )


def _post(site, docs, key, generation=1, status=201, *, parent=None, replace_all=False):
    metadata = dict(
        expected_generation=generation,
        expected_decision_revision_id=parent,
        revisions={d.role: d.business_revision for d in docs},
        layout_profiles={d.role: d.layout_profile for d in docs},
        replace_all=replace_all,
    )
    files = [(d.role, (d.role + ".xlsx", Path(d.original_path).read_bytes())) for d in docs]
    return site.request(
        "POST",
        "/orders/TRIAL/documents",
        status,
        key=key,
        files=files,
        data={"metadata": json.dumps(metadata)},
    )


def _import(site, release, tmp_path, extra, monkeypatch):
    site.runner.repo.install(release)
    site.post(
        "/orders",
        "new",
        dict(
            order_id="TRIAL",
            schema_version="1.0",
            knowledge_snapshot_id=release.snapshot_id,
            context=dict(signal_ids=list(SIGNALS)),
        ),
        201,
    )
    docs = [scoped_trial(tmp_path)[0], _logic(tmp_path, extra)]
    with _old_reader(monkeypatch):
        receipt = _post(site, docs, "original", 0)
    assert "link_policy" not in site.runner.repo.snapshot("TRIAL", 1).context
    assert site.get("/orders/TRIAL")["working_revision_id"] is None
    return docs, receipt


@pytest.mark.parametrize(
    "extra",
    [
        _RESETS,
        _MODE,
        "\nSET communication_id = CAN_52",
        "\nSET network = SAND",
        "\nFUNCTION F-TAG REQUIRED",
    ],
)
def test_retired_v1_needs_all_roles_before_the_first_run(
    site, release, tmp_path, monkeypatch, extra
):
    docs, receipt = _import(site, release, tmp_path, extra, monkeypatch)
    repo = site.runner.repo
    old = repo.snapshot("TRIAL", 1)
    events = repo.events("TRIAL")
    preview = site.get("/orders/TRIAL/imports/IN-1")
    pins = _pins(tmp_path)
    result = _post(site, [pins], "update", status=409)
    assert result["code"] == "WORKBOOK_READER_CHANGED"
    assert repo.events("TRIAL") == events and repo.state("TRIAL").input_generation == 1
    assert not site.runner.store.path(pins.byte_hash).exists()
    upgraded = _post(site, docs, "update")
    assert upgraded["input_generation"] == 2
    assert repo.snapshot("TRIAL", 2).context["link_policy"] == order_sources.LINK_POLICY
    assert _post(site, docs, "update") == upgraded
    assert _post(site, docs, "original", 0) == receipt
    assert repo.snapshot("TRIAL", 1) == old
    assert site.get("/orders/TRIAL/imports/IN-1") == preview


def test_replacing_trigger_still_needs_other_roles(site, release, tmp_path, monkeypatch):
    _import(site, release, tmp_path, _MODE, monkeypatch)
    docs = [_logic(tmp_path)]
    result = _post(site, docs, "alter", status=409)
    assert result["code"] == "WORKBOOK_READER_CHANGED"
    assert site.get("/orders/TRIAL")["input_generation"] == 1
    assert _post(site, docs, "alter", replace_all=True)["input_generation"] == 2
    current = site.runner.repo.snapshot("TRIAL", 2)
    assert [d.role for d in current.documents] == ["logic"]
    assert "link_policy" not in current.context


@pytest.mark.parametrize("update", ["add", "first-mode", "first-v2", "replace-all"])
def test_ordinary_v1_remains_incremental(site, release, tmp_path, monkeypatch, update):
    docs, _ = _import(site, release, tmp_path, "", monkeypatch)
    if update == "first-mode":
        incoming = _logic(tmp_path, _MODE)
    elif update == "first-v2":
        incoming = workbook(tmp_path, "pins", PINS)
    else:
        incoming = _pins(tmp_path)
    drop = update == "replace-all"
    assert _post(site, [incoming], "update", replace_all=drop)["input_generation"] == 2
    current = site.runner.repo.snapshot("TRIAL", 2)
    assert ("link_policy" in current.context) == (update in {"first-mode", "first-v2"})
    assert (docs[0].document_id in {d.document_id for d in current.documents}) != drop


def test_stale_working_decision_does_not_choose_the_link_policy(
    site, release, tmp_path, monkeypatch
):
    trim = scoped_trial(tmp_path)[0]
    with _old_reader(monkeypatch):
        _, _, initial = run_sources(site, release, [trim, _logic(tmp_path)], SIGNALS)
        signed = approve_request(site, initial)
        parent = initial["decision_revision_id"]
        docs = [trim, _logic(tmp_path, _MODE)]
        _post(site, docs, "changed", parent=parent)
    state = site.get("/orders/TRIAL")
    assert state["working_revision_id"] == parent and state["current_revision_id"] is None
    result = _post(site, [_pins(tmp_path)], "mixed", 2, 409, parent=parent)
    assert result["code"] == "WORKBOOK_READER_CHANGED"
    assert site.get("/orders/TRIAL") == state
    assert _post(site, docs, "complete", 2, parent=parent)["input_generation"] == 3
    assert approve_request(site, initial) == signed


@pytest.mark.parametrize("pending,extra", [(True, _MODE), (False, _MODE), (False, "")])
def test_original_policy_after_a_reviewed_fact(
    site, release, tmp_path, monkeypatch, pending, extra
):
    docs = [scoped_trial(tmp_path)[0], _logic(tmp_path, extra)]
    with _old_reader(monkeypatch):
        _, _, initial = run_sources(site, release, docs, SIGNALS)
        [fact] = [f for f in initial["facts"] if f["property"] == "ignore_asleep"]
        command = dict(
            kind="fact",
            fact_id=fact["fact_id"],
            value=False,
            expected_generation=1,
            expected_decision_revision_id=initial["decision_revision_id"],
            basis="Synthetic bench",
            reason="Correct sleep state",
        )
        if pending:
            monkeypatch.setattr("busconfig.review.service.run_pipeline", offline)
        site.post("/orders/TRIAL/clarifications", "answer", command, 503 if pending else 200)
    state = site.get("/orders/TRIAL")
    assert bool(state["pending_clarification"]) == pending and state["input_generation"] == 2
    old = site.runner.repo.snapshot("TRIAL", 2)
    assert old.context["review"]["facts"][0]["value"] is False
    result = _post(
        site,
        [_pins(tmp_path)],
        "mix",
        2,
        409 if extra else 201,
        parent=state["working_revision_id"],
    )
    if extra:
        assert result["code"] == "WORKBOOK_READER_CHANGED"
        assert site.get("/orders/TRIAL") == state
    else:
        assert result["input_generation"] == 3
        assert "review" not in site.runner.repo.snapshot("TRIAL", 3).context
    assert site.runner.repo.snapshot("TRIAL", 2) == old


def test_source_errors_survive_original_policy_check(site, release, tmp_path, monkeypatch):
    docs, receipt = _import(site, release, tmp_path, _MODE, monkeypatch)
    incoming = _pins(tmp_path)
    Path(incoming.original_path).write_bytes(b"invalid workbook")
    assert _post(site, [incoming], "bad", status=422)["code"] == "INVALID_DOCUMENT"
    old = site.runner.store.path(docs[1].byte_hash)
    old.write_bytes(b"damaged")
    other = tmp_path / "replacement"
    other.mkdir()
    changed = [_logic(other)]
    assert _post(site, changed, "replace", status=409)["code"] == "ARTIFACT_MISMATCH"
    old.rename(tmp_path / "unavailable")
    assert _post(site, changed, "replace", status=503)["code"] == "STORAGE_UNAVAILABLE"
    assert _post(site, docs, "original", 0) == receipt
    assert _post(site, [docs[0], *changed], "replace")["input_generation"] == 2


def test_partial_update_preserves_the_reviewed_alias_boundary(site, release, tmp_path, monkeypatch):
    from busconfig.orders import native

    registry = native.reviewed_aliases()
    first, *rest = registry.aliases
    changed = first.model_copy(update={"reviewer": "Previous synthetic reviewer"})
    prior = registry.model_copy(update={"aliases": (changed, *rest)})
    with monkeypatch.context() as old:
        old.setattr(native, "reviewed_aliases", lambda: prior)
        docs, _ = _import(site, release, tmp_path, "", monkeypatch)
    pins = _pins(tmp_path)
    result = _post(site, [pins], "mix", status=409)
    assert result["code"] == "UNSUPPORTED_ORDER_CONTEXT"
    assert _post(site, [*docs, pins], "mix")["input_generation"] == 2


@pytest.mark.parametrize("extra", ["", "\nFUNCTION F-LEVEL REQUIRED"])
def test_reinterpret_same_inventory_after_alias_upgrade(
    site, release, tmp_path, monkeypatch, extra
):
    from busconfig.orders import native

    current = native.reviewed_aliases()
    first, *rest = current.aliases
    assert first.label == "Shelf light"
    update = {"reviewer": "Earlier synthetic authority"}
    if extra:
        update.update(entity_id="MICA-TAG", function_id="F-TAG", source_ref="TAG-ALIAS-OLD")
    changed = first.model_copy(update=update)
    prior = current.model_validate(
        dict(aliases=(changed, *rest), completeness_policies=current.completeness_policies)
    )
    with monkeypatch.context() as old:
        old.setattr(
            native,
            "reviewed_aliases",
            lambda: prior,
        )
        if extra:
            site.runner.repo.install(release)
            from tests.http_cases import create

            create(site, release.snapshot_id)
            docs = [scoped_trial(tmp_path)[0], _logic(tmp_path, extra)]
            original = _post(site, docs, "original", 0)
        else:
            docs, original = _import(site, release, tmp_path, extra, monkeypatch)
    repo = site.runner.repo
    before = repo.snapshot("TRIAL", 1)
    preview = site.get("/orders/TRIAL/imports/IN-1")
    if extra:
        assert before.context["link_policy"] == order_sources.LINK_POLICY
        assert {"F-TAG", "F-LEVEL"} <= {
            i["resolution_target"] for i in preview["issues"] if i["code"] == "SOURCE_CONFLICT"
        }
    partial = _post(site, [_pins(tmp_path)], "partial", status=409)
    assert partial["code"] == "UNSUPPORTED_ORDER_CONTEXT"
    assert repo.state("TRIAL").input_generation == 1
    result = _post(site, docs, "upgrade", replace_all=True)
    assert result["input_generation"] == 2
    after = repo.snapshot("TRIAL", 2)
    assert after.context.get("link_policy") == before.context.get("link_policy")
    assert after.documents == before.documents and after.snapshot_id == before.snapshot_id
    assert after.context["linked_order_v1"] != before.context["linked_order_v1"]
    assert _post(site, docs, "upgrade", replace_all=True) == result
    assert _post(site, docs, "original", 0) == original
    assert _post(site, docs, "repeat", 2, 409, replace_all=True)["code"] == "UNCHANGED_INPUT"
    assert repo.snapshot("TRIAL", 1) == before
    assert site.get("/orders/TRIAL/imports/IN-1") == preview
    receipt = site.post(
        "/orders/TRIAL/runs",
        "resume",
        dict(
            expected_generation=2,
            expected_decision_revision_id=None,
            knowledge_snapshot_id=release.snapshot_id,
        ),
        202,
    )
    run = site.drain(receipt["run_id"])
    assert run["status"] in {"SUCCEEDED", "WAITING_REVIEW"}
    order = repo.evidence(run["result_revision_id"]).order
    assert order.registry == current and not order.issues


def test_rebind_after_old_demand_is_a_reader_conflict(
    site, release, tmp_path, monkeypatch, native_bundle
):
    from busconfig.knowledge.snapshots import compile_knowledge
    from tests.integration.test_extended_demands import mixed

    docs = [scoped_trial(tmp_path)[0], mixed(tmp_path, "v2", "F-TAG", "F-LEVEL", "REQUIRED")]
    with monkeypatch.context() as old:
        for module in (linker, order_sources, validator):
            old.setattr(module, "link_policy", lambda order, registry=None: "order-link-v7")
        preview, _, decision = run_sources(site, release, docs)
        command = dict(
            kind="demand",
            function_id="F-TAG",
            required=False,
            expected_generation=1,
            expected_decision_revision_id=decision["decision_revision_id"],
            basis="Signed trim",
            reason="Confirm previously undisputed absence",
        )
        answer = site.post("/orders/TRIAL/clarifications", "answer", command)
    repo = site.runner.repo
    before = repo.snapshot("TRIAL", 2)
    assert before.context["link_policy"] == "order-link-v7" and "review" in before.context
    current = answer["decision_revision_id"]
    inputs = release.contents.inputs
    membership = inputs.release_membership.model_copy(
        update={"reviewer": "Revised synthetic authority"}
    )
    next_release = compile_knowledge(
        inputs.model_copy(update={"release_membership": membership}),
        directory=native_bundle / "knowledge",
    ).validated_snapshot()
    repo.install(next_release)
    request = dict(
        expected_generation=2,
        expected_decision_revision_id=current,
        knowledge_snapshot_id=next_release.snapshot_id,
        reason="Refresh the released knowledge",
    )
    assert (
        site.post("/orders/TRIAL/context", "refresh", request, 409)["code"]
        == "WORKBOOK_READER_CHANGED"
    )
    assert repo.state("TRIAL").input_generation == 2
    assert _post(site, docs, "complete", 2, parent=current)["input_generation"] == 3
    after = repo.snapshot("TRIAL", 3)
    assert (
        "review" not in after.context and after.context["link_policy"] == order_sources.LINK_POLICY
    )
    assert site.post("/orders/TRIAL/clarifications", "answer", command) == answer
    assert site.get("/orders/TRIAL/imports/IN-1") == preview
    assert repo.snapshot("TRIAL", 2) == before


def test_prior_alias_refresh_preserves_a_committed_approval(site, tmp_path, release, monkeypatch):
    from busconfig.orders import mica, native

    docs = [scoped_trial(tmp_path)[0], _logic(tmp_path)]
    registry = native.reviewed_aliases()
    first, *other = registry.aliases
    earlier = first.model_copy(update={"reviewer": "Earlier synthetic reviewer"})
    with monkeypatch.context() as old:
        for module in (mica, native):
            old.setattr(
                module,
                "reviewed_aliases",
                lambda: registry.model_copy(update={"aliases": (earlier, *other)}),
            )
        preview, _, parent = run_sources(site, release, docs, SIGNALS)
        assert parent["approval_eligible"], parent["issues"]
        signed = approve_request(site, parent)
    revision = parent["decision_revision_id"]
    before = site.runner.repo.snapshot("TRIAL", 1)
    result = _post(site, [_pins(tmp_path)], "new-role", status=409, parent=revision)
    assert result["code"] == "UNSUPPORTED_ORDER_CONTEXT"
    assert (
        site.get("/orders/TRIAL")["current_approval"]["validation_hash"]
        == signed["validation_hash"]
    )
    assert _post(site, docs, "fresh", parent=revision, replace_all=True)["input_generation"] == 2
    assert site.get("/orders/TRIAL")["current_approval"] is None
    assert approve_request(site, parent) == signed
    assert site.runner.repo.snapshot("TRIAL", 1) == before
    assert site.get("/orders/TRIAL/imports/IN-1") == preview

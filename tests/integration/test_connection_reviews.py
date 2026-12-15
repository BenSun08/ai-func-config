"""Current device wiring and reviewed values must obey the native profile."""

import pytest

from busconfig.orders.native import read_order_sources
from tests.integration.test_native_profiles import LOGIC, SWITCH, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial

_TAG = {"Component ID": "MICA-TAG", "Function ID": "F-TAG", "Location": "east"}
_CAN = {
    "Rocker switch ID": "0x52",
    "Network ID": "MINT",
    "Frame format": "STANDARD",
    "Signal ID": "NEAR",
    "Decoding": "BIT6",
}


def connected(tmp_path, mode, *, signed=True):
    docs = scoped_trial(tmp_path)
    if mode == "declaration":
        return scoped_trial(
            tmp_path,
            extra=LOGIC | _TAG | {"Control description": "SET connection_mode = HARDWIRED"},
        )
    row = (
        SWITCH | _TAG | {"Component": "East key", "Functional logic": "设置 mechanism = momentary"}
    )
    if mode == "CAN":
        row.update(_CAN)
    if not signed:
        trim = [
            {"Component": label, "Fitted": False, "Socket": "/", "Signed by": "trim desk"}
            for label in ("Aisle and desk beacons", "Stop request", "Call lamp")
        ]
        docs[0] = workbook(tmp_path, "trim", *trim, version="v1")
    return [*docs, workbook(tmp_path, "switches", row)]


@pytest.mark.parametrize("mode", ["CAN", "HARDWIRED", "declaration"])
def test_application_retains_all_connected_exclusion_evidence(mode, tmp_path, release):
    order = read_order_sources(connected(tmp_path, mode), release)
    [tag] = [r for r in order.root_demands if r.function_id == "F-TAG"]
    assert (tag.demand_state, tag.resolution) == ("UNDETERMINED", "CONFLICT")
    [conflict] = [
        i for i in order.issues if i.code == "SOURCE_CONFLICT" and i.resolution_target == "F-TAG"
    ]
    [subject] = [i.instance_id for i in order.instances if i.function_id == "F-TAG"]
    keys = {"connection_mode", "Fitted", "Signed by"}
    if mode == "CAN":
        keys.update({"communication_id", "network", "frame_format", "signal", "decoding"})
    claims = {f.property: f.assertion_ids for f in order.facts if f.subject_id == subject}
    for key in keys:
        assert set(claims[key]) <= set(conflict.evidence_ids)


@pytest.mark.parametrize("mode", ["CAN", "HARDWIRED", "declaration"])
def test_connection_cannot_be_signed_as_excluded(mode, site, release, tmp_path):
    preview, run, info = run_sources(site, release, connected(tmp_path, mode))
    assert "SOURCE_CONFLICT" in {i["code"] for i in preview["issues"]}
    assert run["status"] == "WAITING_REVIEW"
    deny_signature(site, info)


@pytest.mark.parametrize("required", [False, True])
def test_demand_answer_respects_a_current_switch(required, site, release, tmp_path):
    _, _, info = run_sources(site, release, connected(tmp_path, "CAN", signed=False))
    request = dict(
        kind="demand",
        function_id="F-TAG",
        expected_generation=1,
        expected_decision_revision_id=info["decision_revision_id"],
        required=required,
        basis="Synthetic fitment record",
        reason="Check applicability against the eastern switch",
    )
    response = site.post(
        "/orders/TRIAL/clarifications", "answer", request, 200 if required else 409
    )
    if not required:
        assert response["code"] == "DEMAND_CONFLICT"
        assert site.get("/orders/TRIAL")["input_generation"] == 1
        return
    child = site.get("/decisions/" + response["decision_revision_id"])
    deny_signature(site, child)
    order = site.runner.repo.evidence(child["decision_revision_id"]).order
    [basis] = [b for b in order.demand_evidence if b.function_id == "F-TAG"]
    [mode] = [f for f in order.facts if f.property == "connection_mode"]
    assert set(mode.assertion_ids) <= set(basis.evidence_ids)


def _fact_edit(order, key, value):
    from busconfig.domain.contracts import ReviewedFact, ReviewState

    [fact] = [f for f in order.facts if f.property == key]
    answer = ReviewedFact(
        request_hash="sha256:" + "c" * 64,
        reviewer="Desk",
        reason="Test profile constraints",
        basis="Synthetic source",
        source_revision_id="R1",
        source_fact_id=fact.fact_id,
        fact_id=fact.fact_id,
        subject_id=fact.subject_id,
        function_id="F-LEVEL",
        assertion_ids=fact.assertion_ids,
        property=key,
        value=value,
    )
    return ReviewState(facts=(answer,))


@pytest.mark.parametrize(
    ("key", "value", "valid"),
    [
        ("positions", 0, False),
        ("positions", True, False),
        ("positions", 999, True),
        ("sequence", (0, False, 0), False),
        ("sequence", (1,), False),
        ("sequence", (0, 1000), False),
        ("sequence", (1,) * 17, False),
        ("sequence", (0, 999, 0), True),
        ("mechanism", "UNKNOWN", False),
        ("network", "UNKNOWN", False),
        ("signal", " S ", False),
        ("decoding", "bit7", True),
        ("frame_format", "STANDARD", False),
        ("connection_mode", "HARDWIRED", False),
        ("communication_id", "0x11", False),
    ],
)
def test_rebuild_checks_effective_signal_and_field_domains(tmp_path, release, key, value, valid):
    row = SWITCH | _CAN | {"Rocker switch ID": "0x800", "Frame format": "EXTENDED"}
    docs = [workbook(tmp_path, "switches", row)]
    order = read_order_sources(docs, release)
    assert not order.issues
    review = _fact_edit(order, key, value)
    if valid:
        child = read_order_sources(docs, release, review=review)
        assert not child.issues
        assert any(f.property == key and f.value == value for f in child.facts)
    else:
        with pytest.raises(ValueError, match="reviewed"):
            read_order_sources(docs, release, review=review)


def test_group_identity_requires_original_endpoint_cells(tmp_path, release):
    from tests.integration.test_native_profiles import PINS

    row = PINS | {"Controller endpoint": "PINE/J.9@R1|ASPEN/M.8@R4"}
    docs = [workbook(tmp_path, "pins", row)]
    order = read_order_sources(docs, release)
    [bindings] = [f.value for f in order.facts if f.property == "bindings"]
    review = _fact_edit(order, "bindings", tuple(reversed(bindings)))
    with pytest.raises(ValueError, match="reviewed"):
        read_order_sources(docs, release, review=review)


def _custom_release(tmp_path, key, monkeypatch):
    """Match the proposed invalid value in the library to isolate the order check."""
    import json
    from hashlib import sha256

    from busconfig.knowledge.command import compile_command
    from busconfig.pipeline import load_release
    from synthetic.inputs import iter_order_inputs
    from synthetic.renderers import demo, fixtures

    folder = tmp_path / "knowledge"
    folder.mkdir()
    fixtures.stage_reviewed_knowledge(tmp_path)
    manifest = folder / "knowledge-inputs.json"
    data = json.loads(manifest.read_bytes())
    _, _, world = next(iter_order_inputs(fixtures.WORLDS))
    revisions = world["functions"]["F-LEVEL"]["revisions"]
    if key == "connection_mode":
        monkeypatch.setitem(demo.FIELDS, key, ("STRING_ID", "EQ", "Rocker switch ID"))
        for entry in revisions.values():
            entry[key] = "CAN"
    else:
        revisions["LEVEL-A.1"]["sequence"] = [0, 1000, 0]
    path = folder / data["library"]["original_path"]
    fixtures.save_native(fixtures.library(world), path)
    digest = "sha256:" + sha256(path.read_bytes()).hexdigest()
    data["library"]["byte_hash"] = digest
    manifest.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(demo, "REVIEWED_DOCX", digest)
    demo._author(folder, world)
    assert compile_command(folder, tmp_path / "compiled", publish=True) == 0
    return load_release(tmp_path / "compiled")


@pytest.mark.parametrize(("key", "value"), [("connection_mode", "CAN"), ("sequence", [0, 1000, 0])])
def test_matching_knowledge_cannot_authorize_an_invalid_correction(
    site, tmp_path, monkeypatch, key, value
):
    from tests.integration.test_source_behavior_http import BASE

    release = _custom_release(tmp_path, key, monkeypatch)
    text = BASE + ("\nSET connection_mode = HARDWIRED" if key == "connection_mode" else "")
    _, _, info = run_sources(site, release, scoped_trial(tmp_path, description=text))
    assert not info["can_approve"]
    revision = info["decision_revision_id"]
    packet = site.get(f"/decisions/{revision}/functions/F-LEVEL")
    [target] = [f["fact_id"] for f in packet["facts"] if f["property"] == key]
    answer = dict(
        kind="fact",
        fact_id=target,
        value=value,
        expected_generation=1,
        expected_decision_revision_id=revision,
        basis="Synthetic bench",
        reason="Test exact knowledge match",
    )
    assert site.post("/orders/TRIAL/clarifications", "bad", answer, 409)["code"] == "INVALID_FACT"
    assert site.get("/orders/TRIAL")["input_generation"] == 1
    assert site.get("/decisions/" + revision)["validation_hash"] == info["validation_hash"]
    deny_signature(site, info)


@pytest.mark.parametrize("signed", [False, True])
def test_identical_upload_can_refresh_a_retired_link_policy(
    tmp_path, site, release, monkeypatch, signed
):
    import json
    from pathlib import Path

    from busconfig.domain import order_sources
    from busconfig.orders import linker
    from busconfig.pipeline import run_pipeline
    from busconfig.validation import order as validator
    from tests.integration.test_export_api import approve_request

    docs = connected(tmp_path, "CAN")
    with monkeypatch.context() as old:
        # Unversioned contexts used just the v1 binding and connection fields.
        for module in (linker, order_sources, validator):
            old.setattr(module, "link_policy", lambda order, registry=None: None)
        preview, _, previous = run_sources(site, release, docs)
        assert previous["can_approve"]
        if signed:
            receipt = approve_request(site, previous)
    repo = site.runner.repo
    prior = repo.snapshot("TRIAL", 1)
    assert "link_policy" not in prior.context
    revision = previous["decision_revision_id"]
    url = "/decisions/" + revision
    history = site.get(url)
    assert history["validation_outdated"] and not history["can_approve"]
    assert history["validation_hash"] == previous["validation_hash"]
    old_order = repo.evidence(revision).order
    blocked = run_pipeline(old_order, release)
    assert not blocked.validation.approval_eligible
    assert "SOURCE_REPLAY_MISMATCH" in {i.code for i in blocked.validation.issues}
    if signed:
        assert approve_request(site, previous) == receipt
    else:
        assert history["source_problem"] == "WORKBOOK_READER_CHANGED"
        request = dict(
            expected_generation=1,
            payload_hash=history["payload_hash"],
            validation_hash=history["validation_hash"],
            reason="Attempt stale signature",
        )
        assert (
            site.post(url + "/approvals", "old", request, 409)["code"] == "REPORT_REPLAY_MISMATCH"
        )
    cmd = dict(
        expected_generation=1,
        expected_decision_revision_id=revision,
        knowledge_snapshot_id=release.snapshot_id,
    )
    attempt = site.post("/orders/TRIAL/runs", "retired", cmd, 202)
    assert site.drain(attempt["run_id"])["error_code"] == "WORKBOOK_READER_CHANGED"

    def post(documents, key, status, generation=1):
        metadata = dict(
            expected_generation=generation,
            expected_decision_revision_id=revision,
            revisions={d.role: d.business_revision for d in documents},
            layout_profiles={d.role: d.layout_profile for d in documents},
        )
        files = [
            (d.role, (d.role + ".xlsx", Path(d.original_path).read_bytes())) for d in documents
        ]
        return site.request(
            "POST",
            "/orders/TRIAL/documents",
            status,
            key=key,
            files=files,
            data={"metadata": json.dumps(metadata)},
        )

    assert post(docs[:1], "partial", 409)["code"] == "WORKBOOK_READER_CHANGED"
    modified = tmp_path / "modified"
    modified.mkdir()
    other = workbook(modified, "logic", LOGIC)
    assert post([other], "other", 409)["code"] == "WORKBOOK_READER_CHANGED"
    updated = post(docs, "replace", 201)
    assert updated["input_generation"] == 2
    assert post(docs, "replace", 201) == updated
    assert post(docs, "redundant", 409, 2)["code"] == "UNCHANGED_INPUT"
    assert repo.snapshot("TRIAL", 2).context["link_policy"] == order_sources.LINK_POLICY
    assert repo.snapshot("TRIAL", 1) == prior
    current = site.post("/orders/TRIAL/runs", "new", cmd | {"expected_generation": 2}, 202)
    outcome = site.drain(current["run_id"])
    assert outcome["status"] == "WAITING_REVIEW"
    deny_signature(site, site.get("/decisions/" + outcome["result_revision_id"]))
    assert site.get("/orders/TRIAL/imports/IN-1") == preview
    assert site.get(url)["state"] == "SUPERSEDED"
    if signed:
        assert approve_request(site, previous) == receipt

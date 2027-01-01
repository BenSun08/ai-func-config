from dataclasses import replace
from threading import Event

import pytest
from openpyxl import load_workbook

from busconfig.desktop import records, runs
from busconfig.desktop.boundary import Fault
from busconfig.domain.serialization import canonical_hash
from busconfig.pipeline import run_pipeline
from tests.desktop.expected import ALTERNATIVE, COMPLETE, SYSTEMS


@pytest.mark.parametrize("case", ["complete", "alternative", "missing", "conflict"])
def test_whole_order_pins_and_coverage_across_all_systems(released, prism, case):
    c = released
    binding = c.bind(prism, case)
    result = c.run()
    state = c.state
    assert (
        state["revision"] == result["revision"] and not result["parent"] and not state["confirmed"]
    )
    assert c.rows("revisions") == [result]
    [manifest] = c.rows("trace", target="manifest")
    assert manifest["binding"] == binding["binding"]
    assert manifest["knowledge"] and manifest["ledger"] == binding["ledger"]
    assert manifest["validator"] and manifest["policy"] == "function"
    assert manifest["experience"] == state["experience"] and manifest["library"] == state["library"]
    assert len(manifest["sources"]) == 4 and manifest["connection"] == {"mode": "disabled"}
    assert c.rows("trace", target="model") == [
        {"intended": "disabled", "effective": "disabled", "dispatches": 0, "fallback": None}
    ]
    coverage = c.rows("coverage", limit=2)
    assert {r["system"]: r["function"] for r in coverage} == SYSTEMS
    candidates = c.rows("choices")
    assert len(candidates) == 18
    assert all(r["checks"] for r in candidates)
    assert len(c.rows("choices", target="F-SKY")) == 2
    state_before = c.state
    draft = records.load_draft(c.app.store, result["revision"])
    assert len(draft.order.instances) == 10 and len(draft.plan.assessments) == 9
    assert c.rows("trace", target="rules")[0]["rule_revision_id"] == "CALL-GLOW.1"
    if case in ("complete", "alternative"):
        expected = COMPLETE if case == "complete" else ALTERNATIVE
        assert result["eligible"] and not c.rows("issues")
        assert c.selections() == expected
        assert all(r["eligible"] for r in candidates if r["selected"])
        assert len(c.rows("trace", target="claims")) >= 10
        edges = c.rows("trace", target="dependencies")
        if case == "complete":
            assert any(
                e["source_function_id"] == "F-CALL" and e["target_function_id"] == "F-GLOW"
                for e in edges
            )
        else:
            assert not edges
    else:
        assert not result["eligible"] and c.rows("issues")
        assert not c.selections()
        assert any(i["severity"] == "BLOCKING" for i in c.rows("issues"))
    assert c.reopen() == state_before
    assert c.rows("revisions") == [result]
    assert records.load_draft(c.app.store, result["revision"]) == draft


def test_duplicate_start_and_distinct_run_ids_with_same_content(bound):
    c = bound
    params = c.expected()
    first = c.send("run.start", **params)
    assert c.send("run.start", **params) == first
    r0 = c.wait(first["run"])["r0"]
    later = c.run()
    assert c.send("run.start", **params) == first
    assert len(c.rows("runs")) == len(c.rows("revisions")) == 2
    assert later["run"] != r0["run"] and later["revision"] != r0["revision"]
    assert later["payload"] == r0["payload"] and later["manifest"] != r0["manifest"]
    assert c.selections(r0["revision"]) == c.selections() == COMPLETE
    assert len([e for e in c.rows("events") if e["op"] == "run.finish"]) == 2
    with pytest.raises(Fault, match="NOT_CANCELLABLE"):
        c.mutate("run.cancel", run=r0["run"])


@pytest.mark.parametrize("action", ["cancel", "reopen"])
def test_abort_or_explicit_resume_before_atomic_publish(bound, action):
    c = bound
    entered, release = Event(), Event()

    def pause(where):
        if where == "run_saving":
            entered.set()
            assert release.wait(45)

    c.app.store.inject = pause
    run = c.mutate("run.start")["run"]
    try:
        assert entered.wait(45)
        assert c.send("run.status", run=run)["stage"] == "saving"
        with pytest.raises(Fault, match="RUN_IN_PROGRESS"):
            c.mutate("run.start")
        if action == "cancel":
            c.mutate("run.cancel", run=run)
        else:
            c.reopen()
        assert not c.rows("revisions")
    finally:
        release.set()
    if action == "cancel":
        assert c.wait(run)["status"] == "cancelled"
        with pytest.raises(Fault, match="NOT_RESUMABLE"):
            c.mutate("run.resume", run=run)
        c.reopen()
        assert not c.rows("revisions") and c.state["revision"] is None
    else:
        assert c.wait(run)["status"] == "interrupted"
        c.mutate("run.resume", run=run)
        assert c.wait(run)["r0"]["eligible"] and len(c.rows("revisions")) == 1


def test_scope_of_changed_knowledge_and_corrupted_pin(bound, tmp_path, prism):
    c = bound
    old = c.run()
    assert c.selections() == COMPLETE
    workbook = load_workbook(prism / "library.xlsx")
    workbook.active["B1"] = "PRISM.2"
    path = tmp_path / "library.xlsx"
    workbook.save(path)
    workbook.close()
    c.publish_library(path)
    assert c.state["revision"] is None
    assert c.selections(old["revision"]) == COMPLETE
    with pytest.raises(Fault, match="BIND_ORDER_FIRST"):
        c.run()
    c.bind(prism)
    with pytest.raises(Fault, match="PUBLISH_EXPERIENCE_FIRST"):
        c.run()
    key = c.rows("inputs")[0]["byte_hash"]
    (c.app.store.objects / key[7:]).write_bytes(b"altered")
    with pytest.raises(Fault, match="OBJECT_MISMATCH"):
        c.run()


def test_budget_exhaustion_and_truncated_preparation_cannot_claim_success(bound):
    c = bound
    first = c.run(max_nodes=0)
    assert first["exhausted"] and not first["eligible"] and c.rows("issues")
    context = runs.pinned(c.app.store, first["run"])
    draft = run_pipeline(context.order, context.knowledge, preparation_limit=1)
    assert draft.preparation.pending_function_ids or draft.preparation.issues
    assert not draft.validation.approval_eligible


def test_forged_success_and_parent_cannot_publish(bound, monkeypatch):
    c = bound
    original = runs.compute

    def forged(context, checkpoint):
        draft, model = original(context, checkpoint)
        false = draft.validation.model_copy(update={"checks": (), "report_hash": None})
        assert false.approval_eligible and false.report_hash != draft.validation.report_hash
        return replace(draft, validation=false), model

    monkeypatch.setattr(runs, "compute", forged)
    result = c.wait(c.mutate("run.start")["run"])
    assert result["status"] == "failed" and result["stage"] == "REPORT_MISMATCH"
    assert c.rows("revisions") == [] and c.state["revision"] is None


def test_cross_system_exclusion_blocks_otherwise_independent_choices(released, prism):
    c = released
    [row] = c.rows("experience")
    key = c.edit_experience([row | {"编号": "EX", "作用": "互斥"}])["draft"]
    c.publish_experience(key)
    c.bind(prism)
    result = c.run()
    assert not result["eligible"]
    assert c.rows("trace", target="rejected") or c.rows("issues")
    assert not c.selections()


def test_complete_working_snapshot_detects_tampering(bound):
    c = bound
    r0 = c.run()
    store = c.app.store
    record = store.load(r0["snapshot"])
    assert canonical_hash(record) == r0["snapshot"]
    target = store.objects / record["parts"]["preparation"][7:]
    target.write_bytes(b"altered")
    with pytest.raises(Fault, match="OBJECT_MISMATCH"):
        c.rows("choices")


def test_page_large_discovery_and_nested_search_without_losing_an_entry(bound, monkeypatch):
    import json
    from itertools import groupby

    from busconfig.desktop.commands import MAX_FRAME
    from busconfig.domain.serialization import canonical_json

    c = bound
    r0 = c.run()
    draft = records.load_draft(c.app.store, r0["revision"])
    ids = [f"{n:0128d}" for n in range(9000)]
    discovery = draft.discovery.model_dump(mode="json")
    discovery.update(expanded_revision_ids=ids, scores={key: n for n, key in enumerate(ids)})
    search = draft.plan.search.model_dump(mode="json")
    search.update(searched_revision_ids=ids, passes=[{"revision_ids": ids}])
    assert len(canonical_json(discovery)) > MAX_FRAME and len(canonical_json(search)) > MAX_FRAME
    # Keep the production Session, JSON serialization and frame bounds in this stress case.
    for target, expected in (("discovery", discovery), ("search", search)):
        monkeypatch.setattr(c.app, "read", lambda query, expected=expected: [expected])
        query = {"resource": "trace", "target": target, "limit": 1}
        page = c.send("read", queries=[query])["pages"][0]
        assert len(page["rows"]) == 1 and page["next_cursor"] == 1
        rows = c.rows("trace", target=target, limit=100)
        assert len(rows) == page["total"] and rows[0] == page["rows"][0]
        result = {}
        for section in expected:
            parts = [r for r in rows if r["section"] == section]
            values = []
            for _, group in groupby(parts, key=lambda r: r["offset"]):
                chunk = list(group)
                if "values" in chunk[0]:
                    values.append(chunk[0]["values"])
                else:
                    assert [r["part"] for r in chunk] == list(range(len(chunk)))
                    values.append(json.loads("".join(r["json"] for r in chunk)))
            if isinstance(values[0], list):
                result[section] = [x for block in values for x in block]
            elif isinstance(values[0], dict):
                result[section] = {k: v for block in values for k, v in block.items()}
            else:
                result[section] = values[0]
        assert result == expected


def test_coverage_and_replacements_fit_the_pipe_for_long_ids(bound, monkeypatch):
    from types import SimpleNamespace as Row

    from busconfig.desktop.commands import MAX_FRAME
    from busconfig.domain.serialization import canonical_json

    client = bound
    client.run()
    ids = [f"{i:0128d}" for i in range(9990)]
    assessment = Row(
        function_id="F-SKY",
        candidate_revision_ids=ids,
        demand_state="REQUIRED",
        unresolved_questions=(),
        resolution="PROPOSED",
    )
    items = [Row(config_revision_id=key, eligible=i != 1) for i, key in enumerate(ids)]
    draft = Row(
        discovery=Row(families={}),
        plan=Row(assessments=[assessment], selections={"F-SKY": ids[0]}),
        preparation=Row(pending_function_ids=(), packets={"F-SKY": Row(assessments=items)}),
    )
    assert len(canonical_json(ids)) > MAX_FRAME
    monkeypatch.setattr(records, "load_draft", lambda *_: draft)
    sky = next(row for row in client.rows("coverage", limit=1) if row["function"] == "F-SKY")
    assert sky["candidate_count"] == len(ids) and sky["candidates"] is None
    assert "replaceable" not in sky
    blocks = client.rows("trace", target="alternatives", limit=100)
    assert [r["offset"] for r in blocks] == list(range(0, len(ids), 32))
    assert [key for r in blocks for key in r["candidates"]] == ids
    assert [key for r in blocks for key in r["replaceable"]] == ids[2:]

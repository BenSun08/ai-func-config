"""Development controls for scoped original evidence. No private inputs or live models."""

from contextlib import contextmanager
from datetime import date

import pytest

from busconfig.desktop import intake, records, review, runs
from busconfig.desktop.boundary import Fault
from busconfig.desktop.commands import Page
from busconfig.domain.contracts import LinkedOrder
from busconfig.domain.order_demands import pending_negatives
from busconfig.domain.schedule_facts import ScheduleFacts
from busconfig.domain.serialization import canonical_json
from busconfig.orders.linker import replay_linked_order
from busconfig.orders.replay import replay_issue
from busconfig.validation.constraints import OrderConstraints, RuleContext
from evals.selection.reference import Catalog
from synthetic.renderers.fixtures import save_native
from synthetic.renderers.quartz import SCHEDULES, render, schedule
from tests.desktop.helpers import Client
from tests.desktop.test_native_orders import block, paths
from tests.desktop.test_native_workstation import accept, capture, expected, grants, preview, score

DETAILS = {"scope": "Q", "types": {f"F-Q-S{n}-08_2": {} for n in range(1, 10)}}
SIGNAL = "F-Q-S1-08_2"


def write_originals(folder, changes, *, pair=False):
    for role in SCHEDULES:
        book = schedule(role)
        sheet = book.active
        if pair and role != "vehicle":
            add_pair(sheet, role)
        updates = changes.get(role, {})
        if copy := updates.get("copy"):
            for source, target in copy:
                for col in range(1, sheet.max_column + 1):
                    prior = sheet.cell(source, col)
                    copied = sheet.cell(target, col)
                    copied.value = prior.value
                    copied.data_type = prior.data_type
            sheet["H2"] = sheet["H2"].value + len(copy)
        for cell, value in updates.items():
            if cell != "copy":
                sheet[cell] = value
        save_native(book, folder / f"{role}.xlsx", zip_system=3)
        book.close()


def original(folder, changes, *, pair=False, **options):
    write_originals(folder, changes, pair=pair)
    metadata, ledger, _ = intake.extract_native(paths(folder), **options)
    return intake.link(ledger, metadata, DETAILS)


def root(order, n):
    return next(r for r in order.root_demands if r.function_id == f"F-Q-S{n}-08_2")


def test_different_branches_do_not_vote_on_one_device_scalar(tmp_path):
    changes = {
        "pins": {"copy": [(6, 8)], "B8": "AUX2", "D8": "输入"},
        "logic": {"copy": [(8, 10)], "G10": 100, "F10": "再次提示"},
        "switches": {"copy": [(7, 9)], "E9": "反馈", "G9": True},
    }
    linked = original(tmp_path, changes)
    assert not linked.issues
    assert len(linked.instances) == 10
    assert all(r.demand_state == "REQUIRED" for r in linked.root_demands)
    assert replay_issue(linked) is None
    assert LinkedOrder.model_validate_json(canonical_json(linked)) == linked
    owners = {i.instance_id: i.function_id for i in linked.instances}
    # No arbitrary global scalar when two branches differ.
    for n, key in ((2, "direction"), (5, "window_ms"), (5, "action"), (4, "message_role")):
        assert not any(
            f.property == key and owners.get(f.subject_id) == root(linked, n).function_id
            for f in linked.facts
        )


@pytest.mark.parametrize(
    "role,changes,n,cell,state",
    [
        ("logic", {"F8": "不提示"}, 5, "F8", "CONFLICT"),
        ("logic", {"F8": "无提示"}, 5, "F8", "CONFLICT"),
        ("logic", {"I8": "没有提示"}, 5, "I8", "CONFLICT"),
        ("logic", {"F8": "无须提示"}, 5, "F8", "CONFLICT"),
        ("logic", {"F8": "未提示"}, 5, "F8", "NEEDS_EVIDENCE"),
        ("logic", {"F8": "同上"}, 5, "F8", "NEEDS_EVIDENCE"),
        ("logic", {"F8": "无", "I8": "无"}, 5, "F8", "NEEDS_EVIDENCE"),
        ("pins", {"E6": "无"}, 2, "E6", "NEEDS_EVIDENCE"),
        ("logic", {"F8": "不得不提示"}, 5, "F8", "NEEDS_EVIDENCE"),
        ("logic", {"F8": "禁止在维护时提示"}, 5, "F8", "NEEDS_EVIDENCE"),
        ("logic", {"F8": "禁止提示"}, 5, "F8", "CONFLICT"),
        ("logic", {"F8": "未启用"}, 5, "F8", "CONFLICT"),
        ("logic", {"F8": "首次按下不提示"}, 5, "F8", "CONFLICT"),
        ("logic", {"F8": "在维护时禁止提示"}, 5, "F8", "NEEDS_EVIDENCE"),
        ("logic", {"I8": "首次按下时不提示"}, 5, "I8", "CONFLICT"),
        ("logic", {"I8": "门关闭时关闭提示"}, 5, "I8", "NEEDS_EVIDENCE"),
        ("logic", {"I8": "维护时关闭提示"}, 5, "I8", "NEEDS_EVIDENCE"),
        ("logic", {"I8": "留待另文说明"}, 5, "I8", "NEEDS_EVIDENCE"),
        ("logic", {"I8": "首次按下，不提示。"}, 5, "I8", "CONFLICT"),
        ("logic", {"I8": "首次按下不提示"}, 5, "I8", "CONFLICT"),
        ("logic", {"I8": "首次按下禁止发出提示"}, 5, "I8", "NEEDS_EVIDENCE"),
        ("logic", {"I8": "首次按下不发出提示"}, 5, "I8", "NEEDS_EVIDENCE"),
        ("logic", {"I8": "首次按下时不进行提示"}, 5, "I8", "NEEDS_EVIDENCE"),
        ("logic", {"I8": "再次按下不提示，首次按下不提示"}, 5, "I8", "NEEDS_EVIDENCE"),
        ("logic", {"I8": "首次按下不应进行提示"}, 5, "I8", "NEEDS_EVIDENCE"),
        ("logic", {"F8": "未知"}, 5, "F8", "NEEDS_EVIDENCE"),
        ("logic", {"F8": None}, 5, "F8", "NEEDS_EVIDENCE"),
        ("logic", {"G8": "未知"}, 5, "G8", "NEEDS_EVIDENCE"),
        ("pins", {"E6": "仅预留"}, 2, "E6", "CONFLICT"),
        ("pins", {"E6": "未接"}, 2, "E6", "CONFLICT"),
        ("pins", {"E6": "NC"}, 2, "E6", "NEEDS_EVIDENCE"),
        ("pins", {"E6": "N.C."}, 2, "E6", "NEEDS_EVIDENCE"),
        ("pins", {"E6": "n ／ c"}, 2, "E6", "NEEDS_EVIDENCE"),
        ("vehicle", {"F5": "未选装"}, 1, "F5", "CONFLICT"),
        ("vehicle", {"F5": "仅预留，未安装"}, 1, "F5", "CONFLICT"),
        ("vehicle", {"F5": "不安装"}, 1, "F5", "CONFLICT"),
        ("vehicle", {"F5": "不装配"}, 1, "F5", "CONFLICT"),
        ("vehicle", {"C5": False, "D5": 0, "G5": "设置 pattern = sun"}, 1, "C5", "CONFLICT"),
        ("switches", {"I7": "功能 F-Q-S4-08_2 必需\n设置 enabled = TRUE"}, 4, "I7", "CONFLICT"),
    ],
)
def test_unverified_or_opposed_claim_does_not_enable_a_group(
    tmp_path, role, changes, n, cell, state
):
    linked = original(tmp_path, {role: changes})
    item = root(linked, n)
    assert (item.demand_state, item.resolution) == ("UNDETERMINED", state)
    assert item.function_id not in pending_negatives(linked)
    bad = block(linked, role, cell)
    assert any(bad.block_id in issue.evidence_ids for issue in linked.issues)
    assert all(other.demand_state == "REQUIRED" for other in linked.root_demands if other != item)
    assert replay_issue(linked) is None


def test_scope_and_date_are_replayed_but_legacy_ledgers_keep_original_semantics(tmp_path):
    changes = {"logic": {"copy": [(8, 10)], "G10": 100}}
    old = original(tmp_path, changes, legacy=True)
    assert old.context.schedule is None
    assert {i.code for i in old.issues} == {"SOURCE_CONFLICT"}
    new = original(tmp_path, changes)
    assert new.context.schedule.as_of == date(2026, 5, 1)
    assert new.order_snapshot_id != old.order_snapshot_id
    assert not new.issues
    with pytest.raises(ValueError, match="date"):
        new.context.model_copy(update={"rule_as_of": date(2026, 6, 1)})
    with pytest.raises(ValueError):
        new.model_copy(update={"facts": old.facts})
    assert replay_issue(old) is None
    for order in (new, old):
        assert replay_linked_order(canonical_json(order), order.registry) == order
    metadata, ledger, _ = intake.extract_native(paths(tmp_path))
    downgrade = ledger.model_copy(
        update={"context": ledger.context.model_copy(update={"schedule": None})}
    )
    assert replay_issue(downgrade).code == "SOURCE_REPLAY_MISMATCH"
    with pytest.raises(ValueError, match="Schedule"):
        intake.link(downgrade, metadata, DETAILS)


def add_pair(sheet, role):
    """Two named controls share an endpoint label, pin number, channel and event."""
    sheet["H2"] = 4
    demand = f"功能 {SIGNAL} 必需\n设置 pattern = sun"
    for i, device in enumerate(("ART-1", "ART-2")):
        if role == "pins":
            values = (
                "规划对端",
                ("MAIN", "AUX")[i],
                "017",
                ("输入", "输出")[i],
                "相同请求",
                device,
                "高",
                "/",
                SIGNAL,
                demand,
                "基础订单对端",
            )
        elif role == "switches":
            values = (
                "99",
                SIGNAL,
                "总线",
                ("前", "后")[i],
                ("事件", "反馈")[i],
                "01",
                True,
                device,
                demand,
            )
        else:
            values = (
                device,
                SIGNAL,
                "静止",
                "相同请求",
                "门关闭",
                "提示",
                i * 100,
                "开门",
                "再按不重复",
                demand,
                f"功能 {SIGNAL} 缺席",
            )
        sheet.append(values)


def test_two_devices_are_independent_across_all_four_sources(tmp_path):
    changes = {"pins": {"A9": "仅预留", "K9": "未安装"}, "logic": {"K11": "不提示"}}
    linked = original(tmp_path, changes, pair=True)
    assert not linked.issues and root(linked, 1).demand_state == "REQUIRED"
    scopes = list(ScheduleFacts(linked).trace())
    owners = {i.instance_id for i in linked.instances if i.function_id == SIGNAL}
    assert len(owners) == 2
    for device, controller, direction, kind, time in (
        ("ART-1", "MAIN", "输入", "事件", 0),
        ("ART-2", "AUX", "输出", "反馈", 100),
    ):
        claims = [r for r in scopes if r["device"] == device]
        assert {r["role"] for r in claims} == set(SCHEDULES)
        assert {r["as_of"] for r in claims} == {"2026-05-01"}
        assert all(r["function"] == SIGNAL and not r["contrary"] for r in claims)
        assert {r["value"] for r in claims if r["property"] == "function.required"} == {True}
        values = {r["property"]: r["value"] for r in claims}
        assert (values["peer"], values["event"], values["channel"]) == (
            "相同请求",
            "相同请求",
            "01",
        )
        assert (values["controller"], values["direction"]) == (controller, direction)
        assert (values["message_role"], values["window_ms"]) == (kind, time)
        assert values["exception"] == "再按不重复" and values["reset"] == "开门"
        [window] = [r for r in claims if r["property"] == "window_ms"]
        assert window["unit"] == "ms"
        refs = {ref for r in claims for ref in r["support"] + r["context_evidence"]}
        assert all(
            a.statement_scope == "CURRENT_ORDER"
            for a in linked.assertions
            if a.assertion_id in refs
        )
        assert len({f.subject_id for f in linked.facts if refs.intersection(f.assertion_ids)}) == 1


@pytest.mark.parametrize(
    ("role", "changes", "cell"),
    [
        ("vehicle", {"C6": False, "D6": 0, "F6": "未安装", "G6": None}, "C6"),
        ("switches", {"G10": False, "I10": None}, "G10"),
    ],
)
def test_cross_document_negatives_keep_both_sources(tmp_path, role, changes, cell):
    linked = original(tmp_path, {role: changes}, pair=True)
    assert root(linked, 1).resolution == "CONFLICT"
    [conflict] = [i for i in linked.issues if i.resolution_target == SIGNAL]
    assert block(linked, role, cell).block_id in conflict.evidence_ids
    assert block(linked, "logic", "J11").block_id in conflict.evidence_ids
    assert block(linked, "logic", "K11").block_id not in conflict.evidence_ids


def test_separate_prohibition_and_nonnegative_wording_are_not_global_negatives(tmp_path):
    order = original(
        tmp_path,
        {
            "logic": {
                "copy": [(8, 10)],
                "F8": "不间断提示",
                "D10": "再次按下",
                "F10": "不提示",
                "G10": 100,
                "J10": None,
            },
            "pins": {"E6": "非预留，已接线"},
        },
    )
    assert not order.issues
    assert root(order, 5).demand_state == "REQUIRED"
    facts = [r for r in ScheduleFacts(order).trace() if r["device"] == "PANEL-5"]
    assert {
        (r["context"]["window_ms"], r["value"]) for r in facts if r["property"] == "action"
    } == {(0, "不间断提示"), (100, "不提示")}


def test_contradictory_claims_in_one_branch_keep_each_support_set(tmp_path):
    linked = original(tmp_path, {"logic": {"copy": [(8, 10), (8, 11)], "F10": "闪烁"}})
    assert any(i.code == "SOURCE_CONFLICT" for i in linked.issues)
    rows = [
        r
        for r in ScheduleFacts(linked).trace()
        if r["device"] == "PANEL-5" and r["property"] == "action"
    ]
    assert len(rows) == 2
    first, second = sorted(rows, key=lambda r: r["value"])
    assert first["support"] == second["contrary"] and first["contrary"] == second["support"]
    assert {block(linked, "logic", cell).block_id for cell in ("F8", "F11")} <= set(
        first["support"]
    )
    assert block(linked, "logic", "F10").block_id in first["contrary"]


@pytest.mark.parametrize("opposite", [True, False])
def test_reciprocal_endpoints_use_controller_direction(tmp_path, opposite):
    linked = original(
        tmp_path,
        {
            "pins": {
                "copy": [(6, 8)],
                "E6": "AUX/002",
                "B8": "AUX",
                "C8": "002",
                "E8": "MAIN/001",
                "D8": "输入" if opposite else "输出",
            }
        },
    )
    assert bool(linked.issues) != opposite
    assert (root(linked, 2).resolution == "CONFLICT") != opposite
    same = original(tmp_path, {"pins": {"copy": [(6, 8)], "D8": "输入"}})
    assert root(same, 2).resolution == "CONFLICT"
    ids = {block(same, "pins", cell).block_id for cell in ("D6", "D8")}
    assert any(ids <= set(i.evidence_ids) for i in same.issues)


@pytest.fixture
def bound_original(tmp_path):
    quartz = render(tmp_path / "originals", reviewed=True)
    client = Client(tmp_path)
    try:
        client.create()
        client.publish_library(quartz / "library.docx")
        client.publish_experience(client.import_experience(quartz)["draft"])

        def bind(changes):
            write_originals(quartz / "orders/complete", changes)
            files = grants(client, quartz)
            accept(client, files, preview(client, files))
            return client

        yield bind
    finally:
        client.close()


def test_withheld_second_device_is_not_proof_of_an_order_wide_rule(bound_original):
    client = bound_original(
        {
            "switches": {
                "copy": [(8, 9), (8, 10)],
                "H9": "KEY-7",
                "H10": "KEY-7",
                "E9": "事件",
                "I9": "功能 F-Q-S6-08_2 必需\n设置 pattern = still",
            }
        }
    )
    ctx = runs.inputs(client.app.store, "fixed", 10000)
    result = RuleContext(ctx.order, ctx.knowledge).evaluate({"F-Q-S6-08_2": "C-Q-S6-08_2_01.1"})
    assert not result.effects and result.outcomes[0].outcome == "UNKNOWN"


def test_scope_trace_accepts_structured_values_and_preserves_pending_negatives(tmp_path):
    order = original(
        tmp_path,
        {
            "logic": {"J8": '功能 F-Q-S5-08_2 必需\n设置 pulse_shape = JSON {"x":[1,2]}'},
            "vehicle": {"C8": False, "D8": 0, "G8": "功能 F-Q-S9-08_2 缺席"},
        },
    )
    rows = list(ScheduleFacts(order).trace())
    assert Page(rows=rows, total=len(rows), next_cursor=None).rows == rows
    assert any(r["value"] == {"x": [1, 2]} for r in rows)
    [negative] = [r for r in rows if r["device"] == "FONT" and r["property"] == "function.required"]
    assert negative["value"] is False
    assert set(negative["support"]) == set(pending_negatives(order)[negative["function"]])


@pytest.mark.parametrize(
    ("changes", "annotation", "wanted", "eligible"),
    [
        ({"pins": {"copy": [(6, 8)], "B8": "AUX2", "D8": "输入"}}, "111111111", "111111111", True),
        ({"logic": {"copy": [(8, 10)], "G10": 100}}, "111111111", "111111111", True),
        ({"logic": {"F8": "不提示"}}, "111101111", "111101111", False),
        ({"logic": {"F8": "未知"}}, "1111-1111", "111101111", False),
        ({"pins": {"E6": "仅预留"}}, "1-1111111", "101111111", False),
        ({"logic": {"F8": "无提示"}}, "111101111", "111101111", False),
        ({"logic": {"I8": "没有提示"}}, "111101111", "111101111", False),
        ({"pins": {"E6": "未接"}}, "1-1111111", "101111111", False),
        ({"vehicle": {"F5": "未选装"}}, "-11111111", "011111111", False),
        ({"logic": {"F8": "不得不提示"}}, "1111-1111", "111101111", False),
        ({"pins": {"E6": "NC"}}, "1-1111111", "101111111", False),
        (
            {"logic": {"D8": "再次按下", "F8": "重复", "I8": "再按不重复"}},
            "111101111",
            "111101111",
            False,
        ),
    ],
    ids=(
        "pin",
        "window",
        "negated",
        "unknown",
        "reserved",
        "no-action",
        "no-action-exception",
        "unconnected",
        "unfitted",
        "double-negative",
        "ambiguous-pin",
        "same-press",
    ),
)
def test_scoped_r0_on_matched_development_controls(
    bound_original, tmp_path, changes, annotation, wanted, eligible
):
    client = bound_original(changes)
    head = client.run()
    assert head["eligible"] is eligible and client.selections() == expected(wanted)
    [manifest] = client.rows("trace", target="manifest")
    assert manifest["mapping"] == "scoped-schedules-v1"
    observed = capture(client, head)
    catalog = Catalog.from_release(client.app.store.load(observed.library), observed.library)
    excluded = {"blank": 1} if "-" in annotation else {}
    assert score(tmp_path, catalog, observed, annotation) == (len(expected(wanted)), 0, 0, excluded)
    if "logic" in changes and "copy" in changes["logic"]:
        client.reopen()
        trace = client.rows("scopes", target="F-Q-S5-08_2", revision=head["revision"])
        assert {r["device"] for r in trace} == {"PANEL-5"}
        assert {c["cell"] for r in trace if r["property"] == "window_ms" for c in r["cells"]} == {
            "G8",
            "G10",
        }
        assert {
            r["value"] for r in trace if r["property"] == "window_ms" and r["device"] == "PANEL-5"
        } == {0, 100}


@pytest.mark.parametrize(
    "exception", ["再次按下不提示", "再次按下禁止提示", "再次按下无提示", "无例外", "无"]
)
def test_later_exception_does_not_revoke_the_first_response(tmp_path, exception):
    linked = original(tmp_path, {"logic": {"I8": exception}})
    assert not linked.issues and root(linked, 5).demand_state == "REQUIRED"


def test_same_terminal_direction_is_checked_across_device_ids(tmp_path):
    linked = original(tmp_path, {"pins": {"B9": "MAIN"}}, pair=True)
    ids = {block(linked, "pins", cell).block_id for cell in ("D8", "D9")}
    assert root(linked, 1).resolution == "CONFLICT"
    assert any(ids <= set(i.evidence_ids) for i in linked.issues)


@pytest.mark.parametrize("explicit", [True, False])
def test_an_unknown_does_not_mask_any_negative_claim(tmp_path, explicit):
    clause = "功能 F-Q-S9-08_2 缺席" if explicit else None
    linked = original(tmp_path, {"vehicle": {"C8": False, "D8": 0, "F8": "未知", "G8": clause}})
    function = root(linked, 9).function_id
    pending = pending_negatives(linked)[function]
    negative = {"G8"} if explicit else {"C8", "D8"}
    assert {block(linked, "vehicle", c).block_id for c in negative} <= set(pending)
    item = next(d for d in linked.demand_evidence if d.function_id == function)
    assert block(linked, "vehicle", "F8").block_id in item.unverified_ids
    assert set(item.unverified_ids).isdisjoint(pending)
    assert root(linked, 9).demand_state == "UNDETERMINED"


@pytest.mark.parametrize(
    "enabled,code", [("未知", "UNKNOWN_REQUIRED_FIELD"), (False, "DEPENDENCY_CONFLICT")]
)
def test_dependency_alone_cannot_override_native_evidence(bound_original, enabled, code):
    client = bound_original({"switches": {"I7": None, "G7": enabled}})
    ctx = runs.inputs(client.app.store, "fixed", 10000)
    owner = root(ctx.order, 4).function_id
    branch = OrderConstraints(ctx.order, ctx.knowledge).branch({"F-Q-S6-08_2": "C-Q-S6-08_2_01.1"})
    [failure] = [i for i in branch.issues if i.code == code and i.resolution_target == owner]
    assert {block(ctx.order, "switches", "G7").block_id, "CALL-AIR.1"} <= set(failure.evidence_ids)
    assert (owner in pending_negatives(ctx.order)) == (enabled is False)
    assert not client.run()["eligible"] and owner not in client.selections()


@contextmanager
def previous_binding(bound_original, monkeypatch):
    extract = intake.extract_native
    with monkeypatch.context() as previous:
        previous.setattr(
            intake, "extract_native", lambda *a, **kw: extract(*a, **(kw | {"legacy": True}))
        )
        previous.setattr(runs.Inputs, "require_current_reading", lambda self: None)
        yield bound_original({})


def test_previous_native_binding_is_replayable_but_cannot_issue_new_decisions(
    bound_original, monkeypatch
):
    with previous_binding(bound_original, monkeypatch) as client:
        head = client.run()
    client.reopen()
    before = client.state
    ctx, _, _ = review.replay(client.app.store)
    assert ctx.manifest["mapping"] == intake.MAPPING and ctx.order.context.schedule is None
    with pytest.raises(Fault, match="SCHEDULE_REBIND_REQUIRED"):
        client.confirm(head)
    with pytest.raises(Fault, match="SCHEDULE_REBIND_REQUIRED"):
        client.mutate("run.start")
    assert client.state == before
    bound_original({})
    current = client.run()
    assert current["eligible"] and current["revision"] != head["revision"]
    assert client.selections(head["revision"]) == expected("111111111")


def test_previous_confirmation_can_recover_only_its_already_staged_pair(
    bound_original, monkeypatch, tmp_path
):
    def interrupt(point):
        if point == "after_pair_publish":
            raise OSError("published before acknowledgement")

    with previous_binding(bound_original, monkeypatch) as client:
        receipt = client.confirm(client.run())
        request = client.expected(destination=client.pick(tmp_path, "destination"))
        client.app.store.inject = interrupt
        with pytest.raises(Fault, match="STORAGE_ERROR"):
            client.send("export.pair", **request)
    client.reopen()
    assert review.current(client.app.store)[-1] == receipt["receipt"]
    [pending] = client.rows("exports", target="pending")
    with pytest.raises(Fault, match="SCHEDULE_REBIND_REQUIRED"):
        client.mutate("export.pair", destination=client.pick(tmp_path, "destination"))
    recovered = client.mutate(
        "export.recover", original=request["key"], destination=client.pick(tmp_path, "destination")
    )
    assert recovered["files"] == pending["files"] and not client.rows("exports", target="pending")


def test_previous_interrupted_run_cannot_resume_with_the_old_reader(bound_original, monkeypatch):
    def unavailable(**kwargs):
        raise RuntimeError("thread could not start")

    with previous_binding(bound_original, monkeypatch) as client, monkeypatch.context() as fault:
        fault.setattr(runs, "Thread", unavailable)
        run = client.mutate("run.start")["run"]
    client.reopen()
    with pytest.raises(Fault, match="SCHEDULE_REBIND_REQUIRED"):
        client.mutate("run.resume", run=run)
    assert client.send("run.status", run=run)["status"] == "interrupted"
    assert not client.rows("revisions")


def test_two_opposed_values_in_one_cell_keep_both_links(tmp_path):
    owner = "F-Q-S5-08_2"
    order = original(
        tmp_path,
        {
            "logic": {
                "J8": (
                    f"功能 {owner} 必需\n设置 pattern = pulse\n"
                    "设置 pattern = steady\n设置 volume = 0"
                )
            }
        },
    )
    values = [row for row in records.scopes(order, owner) if row["property"] == "pattern"]
    assert {row["value"] for row in values} == {"pulse", "steady"}
    for row in values:
        assert {(c["side"], c["cell"], c["label"]) for c in row["cells"]} == {
            ("support", "J8", "pattern"),
            ("contrary", "J8", "pattern"),
        }


@pytest.mark.parametrize(
    "event,exception",
    [
        ("再次按下", "再按不重复"),
        ("第二次按下", "再次按下不重复"),
        ("再按", "第二次按下时不重复"),
        (" 再次 按下", "再按不重复"),
    ],
)
def test_repeat_exception_on_the_current_event_cannot_enable_repetition(tmp_path, event, exception):
    linked = original(tmp_path, {"logic": {"D8": event, "F8": "重复", "I8": exception}})
    assert root(linked, 5).resolution == "CONFLICT"
    assert any(block(linked, "logic", "I8").block_id in i.evidence_ids for i in linked.issues)


@pytest.mark.parametrize("case", ["later", "required", "unknown", "same", "ambiguous"])
def test_distinct_inactive_event_does_not_require_a_second_setting(bound_original, case):
    other = {"copy": [(8, 10)], "F10": "不提示", "J10": None}
    if case != "same":
        other.update({"D10": "再次按下", "G10": 100})
    if case in {"required", "ambiguous"}:
        other.update({"F10": "提示", "J10": "功能 F-Q-S5-08_2 必需"})
        if case == "required":
            other["I10"] = None
    elif case == "unknown":
        other["F10"] = "未知"
    client = bound_original({"logic": other})
    head = client.run()
    assert head["eligible"] is (case == "later")
    if case == "later":
        assert client.selections() == expected("111111111")
    elif case in {"same", "unknown", "ambiguous"}:
        assert client.selections() == expected("111101111")
    else:
        assert root(intake.replay(client.app.store)[-1], 5).function_id not in client.selections()


@pytest.mark.parametrize("alias", ["再按", "第二次按下", " 再次 按下"])
@pytest.mark.parametrize("action", ["提示", "报警"])
def test_event_aliases_cannot_hide_opposed_actions_or_create_a_false_conflict(
    tmp_path, alias, action
):
    linked = original(
        tmp_path,
        {
            "logic": {
                "copy": [(8, 10)],
                "D8": "再次按下",
                "F8": "提示",
                "I8": "无",
                "D10": alias,
                "F10": action,
                "I10": "无",
            }
        },
    )
    assert replay_issue(linked) is None
    rows = list(ScheduleFacts(linked).trace("F-Q-S5-08_2"))
    [event] = [r for r in rows if r["property"] == "event"]
    assert event["value"] == "再次按下" and not event["contrary"]
    d8, d10 = (block(linked, "logic", k) for k in ("D8", "D10"))
    assert {d8.block_id, d10.block_id} <= set(event["support"])
    assert d8.raw_text == "再次按下" and d10.raw_text == alias
    assert not any(
        f.property == "event" and set(f.assertion_ids) & set(event["support"]) for f in linked.facts
    )
    values = [r for r in rows if r["property"] == "action"]
    if action == "提示":
        assert len(values) == 1 and not values[0]["contrary"]
        assert not linked.issues and root(linked, 5).demand_state == "REQUIRED"
    else:
        assert {r["value"] for r in values} == {"提示", "报警"}
        assert values[0]["support"] == values[1]["contrary"]
        assert values[1]["support"] == values[0]["contrary"]
        ids = {block(linked, "logic", k).block_id for k in ("F8", "F10")}
        assert any(
            i.code == "SOURCE_CONFLICT" and ids <= set(i.evidence_ids) for i in linked.issues
        )


@pytest.mark.parametrize("peer", ["AUX / 017", "AUX／017", "AUX　／　017"])
def test_a_literal_reciprocal_endpoint_survives_horizontal_spacing(tmp_path, peer):
    conflict = original(tmp_path, {"pins": {"E8": peer, "D9": "输入"}}, pair=True)
    ids = {block(conflict, "pins", key).block_id for key in ("D8", "D9", "E8")}
    assert root(conflict, 1).resolution == "CONFLICT"
    assert any(ids <= set(i.evidence_ids) for i in conflict.issues)


@pytest.mark.parametrize("peer", ["AUX/17", "AUX\n/017", "信号 AUX/017", "AUX/017（规划）"])
def test_a_label_or_different_pin_cannot_establish_a_reciprocal_endpoint(tmp_path, peer):
    linked = original(tmp_path, {"pins": {"E8": peer, "D9": "输入"}}, pair=True)
    assert not linked.issues and root(linked, 1).demand_state == "REQUIRED"


@pytest.mark.parametrize("later", [False, True])
def test_behavior_request_is_a_positive_claim_on_its_own_branch(tmp_path, later):
    request = "COMPOSE PAIR CLAUSES emit,activate DOMAIN powered INTERFACE linked"
    update = {"F8": "不提示", "J8": request}
    if later:
        update = {
            "copy": [(8, 10)],
            "D10": "再次按下",
            "G10": 100,
            "F10": "不提示",
            "J10": request,
        }
    linked = original(tmp_path, {"logic": update})
    [clause] = [c for c in linked.clauses if c.raw_text == request]
    assert clause.kind == "BEHAVIOR" and clause.requirement_id
    assert root(linked, 5).resolution == "CONFLICT"
    action = block(linked, "logic", "F10" if later else "F8")
    assert any(
        {action.block_id, clause.clause_id, clause.source_span.block_id} <= set(issue.evidence_ids)
        for issue in linked.issues
        if issue.code == "SOURCE_CONFLICT"
    )
    views = list(ScheduleFacts(linked).trace(root(linked, 5).function_id))
    assert any(
        row["property"] == "function.required"
        and row["value"] is True
        and clause.clause_id in row["support"]
        for row in views
    )
    [owner] = [i for i in linked.instances if i.function_id == root(linked, 5).function_id]
    assert not any(
        f.subject_id == owner.instance_id and f.property == "pattern" for f in linked.facts
    )
    assert replay_issue(linked) is None


def test_review_of_missing_schedule_cells_rechecks_only_the_answered_device(
    bound_original, tmp_path
):
    from busconfig.desktop.delivery import cells
    from synthetic.renderers.desktop import library

    c = bound_original({"logic": {"F8": None}, "pins": {"E6": "未知"}})
    folder = tmp_path / "originals"
    book = library()
    book.active["B1"] = "Q.1"
    names = {"F-Q-S5-08_2": ("action", "ALERT"), "F-Q-S2-08_2": ("peer", "LIGHT")}
    for i, row in enumerate(c.rows("library", target="published"), 3):
        if row["function"] in names:
            key, value = names[row["function"]]
            row["condition"] += f"\n设置 {key} = {value}"
        for column, value in enumerate(cells(row), 1):
            book.active.cell(i, column).value = value
    book.save(folder / "library.xlsx")
    book.close()
    c.publish_library(folder / "library.xlsx")
    c.publish_experience(c.import_experience(folder)["draft"])
    files = grants(c, folder)
    accept(c, files, preview(c, files))
    first = c.run()
    assert not first["eligible"]
    before = records.load_draft(c.app.store, first["revision"]).order
    for owner, (key, value) in names.items():
        [fact] = [f for f in c.rows("targets", target=owner) if f["property"] == key]
        assert fact["value_state"] == "MISSING"
        head = c.edit(
            dict(action="clarify", target=fact["fact_id"], value=value, reason="现场复核")
        )
        order = records.load_draft(c.app.store, head["revision"]).order
        assert order.assertions == before.assertions and order.source_blocks == before.source_blocks
        [demand] = [d for d in order.demand_evidence if d.function_id == owner]
        assert not demand.unverified_ids
        assert root(order, 5).demand_state == "REQUIRED"
        assert owner in c.selections()
        if key == "action":
            assert not head["eligible"] and root(order, 2).demand_state == "UNDETERMINED"
    assert head["eligible"] and len(c.selections()) == 9
    c.reopen()
    assert c.confirm(head)["revision"] == head["revision"]
    assert records.load_draft(c.app.store, first["revision"]).order == before


@pytest.mark.parametrize("opposite", [False, True])
def test_composed_and_explicit_demands_in_one_cell_keep_both_clauses(tmp_path, opposite):
    text = "COMPOSE PAIR CLAUSES emit,activate DOMAIN powered INTERFACE linked"
    claim = "功能 F-Q-S5-08_2 " + ("缺席" if opposite else "必需")
    order = original(tmp_path, {"logic": {"J8": text + "\n" + claim}})
    ids = {c.raw_text: c.clause_id for c in order.clauses if c.raw_text in {text, claim}}
    rows = {
        r["value"]: r
        for r in ScheduleFacts(order).trace(root(order, 5).function_id)
        if r["property"] == "function.required"
    }
    assert ids[text] in rows[True]["support"]
    if opposite:
        assert ids[text] in rows[False]["contrary"] and ids[claim] in rows[True]["contrary"]
        assert root(order, 5).resolution == "CONFLICT"
    else:
        assert ids[claim] in rows[True]["support"] and not rows[True]["contrary"]


def _answer(ledger, metadata, fact, function, value):
    from busconfig.domain.contracts import ReviewedFact, ReviewState

    answer = ReviewedFact(
        request_hash="sha256:" + "b" * 64,
        source_revision_id="R1",
        reviewer="desk",
        reason="仅核实当前设备",
        basis="合成复查记录",
        source_fact_id=fact.fact_id,
        fact_id=fact.fact_id,
        subject_id=fact.subject_id,
        function_id=function,
        property=fact.property,
        assertion_ids=fact.assertion_ids,
        value=value,
    )
    return intake.link(ledger, metadata, DETAILS, ReviewState(facts=(answer,)))


def test_schedule_answers_cannot_mask_counterevidence_or_supply_another_device(tmp_path):
    write_originals(tmp_path, {"logic": {"F10": None, "F11": "未知"}}, pair=True)
    metadata, ledger, _ = intake.extract_native(paths(tmp_path))
    order = intake.link(ledger, metadata, DETAILS)
    cells = [block(order, "logic", cell).block_id for cell in ("F10", "F11")]
    first = next(a for a in order.assertions if cells[0] in a.source_block_ids)
    [fact] = [f for f in order.facts if first.assertion_id in f.assertion_ids]
    revised = _answer(ledger, metadata, fact, SIGNAL, "提示")
    [basis] = [d for d in revised.demand_evidence if d.function_id == SIGNAL]
    assert cells[0] not in basis.unverified_ids and cells[1] in basis.unverified_ids
    assert root(revised, 1).demand_state == "UNDETERMINED"
    contrary = _answer(ledger, metadata, fact, SIGNAL, "不提示")
    assert root(contrary, 1).resolution == "CONFLICT"
    assert any(
        contrary.context.review.facts[0].request_hash in issue.evidence_ids
        for issue in contrary.issues
        if issue.code == "SOURCE_CONFLICT"
    )
    for owner, value in ((SIGNAL, False), (SIGNAL, "/"), (SIGNAL, "待定"), ("F-Q-S5-08_2", "提示")):
        with pytest.raises(ValueError):
            _answer(ledger, metadata, fact, owner, value)


def test_one_scalar_cannot_clarify_distinct_branch_inputs(tmp_path):
    changes = {"logic": {"copy": [(8, 10)], "F8": None, "F10": None, "G10": 100}}
    write_originals(tmp_path, changes)
    metadata, ledger, _ = intake.extract_native(paths(tmp_path))
    order = intake.link(ledger, metadata, DETAILS)
    [fact] = [f for f in order.facts if f.property == "action" and len(f.assertion_ids) == 2]
    with pytest.raises(ValueError, match="Invalid schedule clarification"):
        _answer(ledger, metadata, fact, "F-Q-S5-08_2", "提示")


@pytest.mark.parametrize("guard", [False, True])
def test_review_basis_follows_only_the_interpreted_cells(tmp_path, guard):
    edits = {"I8": "首次按下不提示"} if guard else {"D8": None}
    write_originals(tmp_path, {"logic": {"F8": None, **edits}})
    metadata, ledger, _ = intake.extract_native(paths(tmp_path))
    order = intake.link(ledger, metadata, DETAILS)
    owner = root(order, 5).function_id
    action = block(order, "logic", "F8")
    [ref] = [a.assertion_id for a in order.assertions if action.block_id in a.source_block_ids]
    [fact] = [f for f in order.facts if ref in f.assertion_ids]
    revised = _answer(ledger, metadata, fact, owner, "提示")
    [answer] = revised.context.review.facts
    [basis] = [d for d in revised.demand_evidence if d.function_id == owner]
    if guard:
        assert root(revised, 5).resolution == "CONFLICT"
        assert any(
            answer.request_hash in issue.evidence_ids
            for issue in revised.issues
            if issue.code == "SOURCE_CONFLICT"
        )
    else:
        assert root(revised, 5).demand_state == "UNDETERMINED"
        assert block(order, "logic", "D8").block_id in basis.unverified_ids
        assert answer.request_hash not in basis.unverified_ids
        assert all(answer.request_hash not in issue.evidence_ids for issue in revised.issues)


@pytest.mark.parametrize("missing", [None, "/", "未知", "不适用"])
@pytest.mark.parametrize(
    "pins",
    [
        {"E8": "AUX / 017", "D9": "输入", "H8": "常用"},
        {"E8": "AUX / 017", "D9": "输入", "H9": "常用"},
        {"B9": "MAIN", "H9": "常用"},
    ],
)
def test_incomplete_multiplex_cannot_separate_opposing_directions(tmp_path, pins, missing):
    edits = {"H8": missing, "H9": missing} | pins
    linked = original(tmp_path, {"pins": edits}, pair=True)
    _unverified_pair(linked, 1, "pins", ("D8", "D9", "E8", "H8", "H9"))


@pytest.mark.parametrize("other,mode", [("输入", "维护"), ("输出", "/"), ("输出", "常用")])
def test_a_distinct_mode_or_consistent_direction_needs_no_repair(tmp_path, other, mode):
    pins = {"E8": "AUX / 017", "D9": other, "H8": "常用", "H9": mode}
    linked = original(tmp_path, {"pins": pins}, pair=True)
    assert not linked.issues and root(linked, 1).demand_state == "REQUIRED"


def _unverified_pair(linked, n, role, cells):
    item = root(linked, n)
    assert (item.demand_state, item.resolution) == ("UNDETERMINED", "NEEDS_EVIDENCE")
    ids = {block(linked, role, key).block_id for key in cells}
    [basis] = [d for d in linked.demand_evidence if d.function_id == item.function_id]
    assert ids <= set(basis.unverified_ids)
    assert any(
        i.code == "UNKNOWN_REQUIRED_FIELD" and ids <= set(i.evidence_ids) for i in linked.issues
    )
    assert all(r.demand_state == "REQUIRED" for r in linked.root_demands if r != item)
    assert replay_issue(linked) is None


@pytest.mark.parametrize(
    "key,output,other",
    [
        ("G10", "F", "报警"),
        ("E10", "F", "报警"),
        ("C8", "F", "报警"),
        ("D10", "F", "报警"),
        ("G8", "H", "断电"),
        ("G10", "I", "再按不重复"),
    ],
)
def test_missing_branch_qualifier_cannot_hide_competing_effects(tmp_path, key, output, other):
    edits = {
        "copy": [(8, 10)],
        "D8": "再次按下",
        "I8": "无",
        "D10": "再按",
        "I10": "无",
        key: "/",
        output + "10": other,
    }
    if output == "I":
        edits.update(D8="首次按下", D10="首次按下")
    linked = original(tmp_path, {"logic": edits})
    _unverified_pair(linked, 5, "logic", (key, "D8", "D10", output + "8", output + "10"))


@pytest.mark.parametrize(
    "distinct", [{"G10": 100}, {"E10": "门打开"}, {"D10": "松开"}, {"F10": "提示"}]
)
def test_known_separation_or_same_action_with_partial_context_is_preserved(tmp_path, distinct):
    edits = {"copy": [(8, 10)], "C10": "/", "F10": "报警", "I8": "无", "I10": "无"}
    linked = original(tmp_path, {"logic": edits | distinct})
    assert not linked.issues and root(linked, 5).demand_state == "REQUIRED"


@pytest.mark.parametrize(
    "role,n,edits,cells",
    [
        ("pins", 2, {"copy": [(6, 8)], "H8": "常用", "G8": "低"}, ("G6", "G8", "H6", "H8")),
        ("pins", 2, {"copy": [(6, 8)], "H8": "常用", "E8": "新灯"}, ("E6", "E8", "H6", "H8")),
        ("vehicle", 1, {"copy": [(5, 9)], "E9": "/", "D9": 2}, ("E5", "E9", "D5", "D9")),
    ],
)
def test_partial_native_identity_does_not_hide_disagreeing_values(tmp_path, role, n, edits, cells):
    linked = original(tmp_path, {role: edits})
    _unverified_pair(linked, n, role, cells)


@pytest.mark.parametrize(
    "role,n,edits",
    [
        ("pins", 2, {"copy": [(6, 8)], "D8": "输入", "H8": "常用"}),
        ("logic", 5, {"copy": [(8, 10)], "F10": "报警", "G10": "/"}),
    ],
)
def test_partial_conflicts_are_not_confirmable_after_reopen(bound_original, role, n, edits):
    c = bound_original({role: edits})
    head = c.run()
    assert not head["eligible"]
    c.reopen()
    order = records.load_draft(c.app.store, head["revision"]).order
    item = root(order, n)
    assert item.function_id not in c.selections()
    assert len(c.selections()) == 8
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        c.confirm(head)


@pytest.mark.parametrize("enabled,triggered", [("未知", False), (True, True)])
def test_a_setting_alone_cannot_bypass_an_unverified_input(bound_original, enabled, triggered):
    client = bound_original({"switches": {"I8": "设置 pattern = flash", "G8": enabled}})
    ctx = runs.inputs(client.app.store, "fixed", 10000)
    assert not ctx.order.issues
    evaluation = RuleContext(ctx.order, ctx.knowledge).evaluate({"F-Q-S6-08_2": "C-Q-S6-08_2_01.1"})
    assert bool(evaluation.effects) is triggered
    if not triggered:
        assert evaluation.outcomes[0].outcome == "UNKNOWN"

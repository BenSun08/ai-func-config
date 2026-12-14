"""Shared arbitration must cover the physical output behind each reviewed OUT port."""

import pytest
from test_behavior import eq, rule
from test_planner import resources_example, select

from busconfig.domain.contracts import BehaviorSpec, SignalPort
from busconfig.validation.order import validate_order


def driven(candidate, name, value, *, defaults=False, encoding="ACTIVE_HIGH", source="K-1"):
    port = SignalPort(
        name=name,
        direction="OUT",
        signal_identity="LOAM/P.1",
        polarity_or_encoding=encoding,
        timing="continuous",
        reset="n/a",
        evidence_ids=("K-1",),
    )
    behavior = BehaviorSpec(
        rules=() if defaults else (rule(eq("A"), name, value=value),),
        defaults={name: value} if defaults else {},
        evidence_ids=(source,),
    )
    return candidate.model_copy(update={"formal_behavior": behavior, "ports": (port,)})


@pytest.mark.parametrize("same_name", [True, False])
@pytest.mark.parametrize("defaults", [True, False])
@pytest.mark.parametrize("alternative", [True, False])
def test_opposed_logical_drives_conflict_on_the_same_physical_output(
    tmp_path, same_name, defaults, alternative
):
    order, k = resources_example(tmp_path, arbitration="POLICY")
    a, b, c = k.config_revisions
    a = driven(a, "DRIVE_C", True, defaults=defaults)
    c = driven(c, "DRIVE_C" if same_name else "DRIVE_L", False, defaults=defaults)
    k = k.model_copy(update={"config_revisions": (a, b, c) if alternative else (a, c)})
    plan = select(order, k)
    assert dict(plan.selections) == ({"F-CALL": "C2", "F-LAMP": "L1"} if alternative else {})
    assert any("RESOURCE_CONFLICT" in row.reasons for row in plan.rejected_branches)
    proposal = plan.model_copy(update={"selections": {"F-CALL": "C1", "F-LAMP": "L1"}})
    report = validate_order(order, proposal, k)
    assert not report.approval_eligible and "RESOURCE_CONFLICT" in {i.code for i in report.issues}


@pytest.mark.parametrize("options", [{}, {"encoding": "ACTIVE_LOW"}, {"source": "OTHER"}])
def test_shared_drives_need_matching_encoding_and_native_definition(tmp_path, options):
    order, k = resources_example(tmp_path, arbitration="POLICY")
    a, b, c = k.config_revisions
    a = driven(a, "DRIVE_C", True, **options)
    c = driven(c, "DRIVE_L", True)
    k = k.model_copy(update={"config_revisions": (a, b, c)})
    plan = select(order, k)
    assert dict(plan.selections) == {"F-CALL": "C2" if options else "C1", "F-LAMP": "L1"}
    assert validate_order(order, plan, k).approval_eligible


@pytest.mark.parametrize(
    "kind", ["same", "alias", "defaults", "unbound", "overlap", "partial", "evidence", "timed"]
)
def test_matching_but_contradictory_drives_never_justify_sharing(tmp_path, kind):
    from test_behavior import rule

    order, k = resources_example(tmp_path, arbitration="POLICY")
    a, _, c = k.config_revisions

    def invalid(revision, name):
        destination = "UNMAPPED" if kind == "unbound" else name
        other = "LOAM/P.1" if kind == "alias" else destination
        baseline = driven(revision, name, True)
        assignments = (
            rule(eq("A"), destination),
            rule(eq("B" if kind == "overlap" else "A"), other, False),
        )
        kw = {}
        if kind == "defaults":
            assignments = ()
            kw["defaults"] = {name: True, "LOAM/P.1": False}
        elif kind == "partial":
            assignments = assignments[:1]
            kw["mode"] = "SATISFY_SPECIFIED_CONDITIONS"
        elif kind == "timed":
            assignments = (rule(eq("A"), destination, delay_ms=10),)
        elif kind == "evidence":
            assignments = assignments[:1]
        behavior = BehaviorSpec(
            rules=assignments, evidence_ids=("OTHER" if kind == "evidence" else "K-1",), **kw
        )
        return baseline.model_copy(update={"formal_behavior": behavior})

    k = k.model_copy(update={"config_revisions": (invalid(a, "DRIVE_C"), invalid(c, "DRIVE_L"))})
    plan = select(order, k)
    assert not plan.selections
    forced = plan.model_copy(update={"selections": {"F-CALL": "C1", "F-LAMP": "L1"}})
    report = validate_order(order, forced, k)
    assert not report.approval_eligible and "UNVERIFIED_RESOURCE" in {i.code for i in report.issues}


@pytest.mark.parametrize("defaults_only", [True, False])
def test_disjoint_or_constant_drives_can_share(tmp_path, defaults_only):
    order, k = resources_example(tmp_path, arbitration="POLICY")
    a, _, c = k.config_revisions

    def valid(revision, name):
        baseline = driven(revision, name, True, defaults=defaults_only)
        if defaults_only:
            return baseline
        spec = BehaviorSpec(
            rules=(rule(eq("A"), name), rule(eq("A", False), "LOAM/P.1", False)),
            evidence_ids=("K-1",),
        )
        return baseline.model_copy(update={"formal_behavior": spec})

    k = k.model_copy(update={"config_revisions": (valid(a, "DRIVE_C"), valid(c, "DRIVE_L"))})
    plan = select(order, k)
    assert dict(plan.selections) == {"F-CALL": "C1", "F-LAMP": "L1"}
    assert validate_order(order, plan, k).approval_eligible

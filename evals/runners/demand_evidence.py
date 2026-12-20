"""Verify current applicability directly from the registered Mica rows and clauses."""

from collections import defaultdict
from dataclasses import dataclass, field

from evals.runners.disposition import _source_rejections
from evals.runners.records import _identifier, _indexed, equal, require
from evals.runners.references import CATALOG


@dataclass
class _Support:
    refs: set[str] = field(default_factory=set)
    votes: set[bool] = field(default_factory=set)
    policies: set[str] = field(default_factory=set)
    excluded: set[str] = field(default_factory=set)
    disputed: bool = False
    explicit_absence: bool = False


def _fitment(order, rows, cells, layouts, entities, owners, support):
    covered = set()
    policies = {
        (p["layout_profile"], p["subject"], p["function_id"]): p
        for p in order["registry"]["completeness_policies"]
    }
    signatures = {
        f["subject_id"]: f["value"]
        for f in order["facts"]
        if f["property"] == "Signed by" and f["value_state"] == "KNOWN"
    }
    for row, columns in rows.items():
        if "Fitted" not in columns:
            continue
        device = entities[row]
        owner = owners[device]
        label, fitted, signer = (cells[columns[k]] for k in ("Component", "Fitted", "Signed by"))
        policy = policies.get((layouts[columns["Component"]], label["value"], owner))
        if (
            not policy
            or any(
                a["statement_scope"] != "CURRENT_ORDER" or a["value_state"] != "KNOWN"
                for a in (label, fitted, signer)
            )
            or type(fitted["value"]) is not bool
            or signatures.get(device) != policy["signer"]
            or signer["value"] != policy["signer"]
        ):
            continue
        covered.add(fitted["assertion_id"])
        basis = support[owner]
        basis.refs.update([fitted["assertion_id"], signer["assertion_id"], policy["source_ref"]])
        basis.policies.add(policy["policy_id"])
        basis.votes.add(fitted["value"])
        if not fitted["value"]:
            basis.excluded.add(device)
    return covered


def _assessment(owner, basis, covered):
    state, resolution, questions = "UNDETERMINED", "NEEDS_EVIDENCE", []
    if basis.disputed or len(basis.votes) > 1:
        resolution = "CONFLICT"
        questions = [f"Is {owner} required? Resolve conflicting current applicability evidence."]
    elif True in basis.votes:
        state = "REQUIRED"
    elif covered:
        state, resolution = "NOT_REQUIRED", "EXCLUDED"
    else:
        questions = [f"Confirm whether {owner} is required for this order."]
    return dict(
        function_id=owner,
        demand_state=state,
        resolution=resolution,
        unresolved_questions=questions,
        candidate_revision_ids=[],
        preferred_config_revision_id=None,
    )


def _interpretation_complete(order):
    # Fully mapped Mica workbooks can have unparsed clauses or raw decision
    # blockers. A later join or fact dispute cannot change source completeness.
    issues = _source_rejections(order)
    for clause in order["clauses"]:
        if clause["disposition"] == "UNRESOLVED":
            ref = clause["clause_id"]
            refs = sorted([ref, clause["source_span"]["block_id"]])
            issues.append(("UNPARSED_REQUIREMENT", ref, refs))
    snapshot = order["order_snapshot_id"]
    expected = sorted(_identifier(code, snapshot, target, refs) for code, target, refs in issues)
    reported = order.get("source_issue_ids", [])
    equal(sorted(reported), expected, "Wrong interpretation blockers")
    equal(
        [i["issue_id"] for i in order["issues"][: len(expected)]],
        reported,
        "Missing interpretation blockers",
    )
    return not expected


_CONNECTION_FIELDS = {
    "connection_mode",
    "network",
    "frame_format",
    "signal",
    "decoding",
    "communication_id",
    "call_interface",
    "controller",
    "connector",
    "pin",
    "hardware_revision",
    "port_role",
    "direction",
    "bindings",
}


def _connection(fact, owner, linked):
    field = fact["property"]
    if field in {"Current connection", "binding"}:
        return True
    return linked and (field in _CONNECTION_FIELDS or owner == "F-LAMP" and field == "input")


def verify_demands(order, cells, entities, rows, layouts, ambiguous, origins):
    """Bind the complete proof before its references can expand any candidate packet."""
    owners = {i["instance_id"]: i["function_id"] for i in order["instances"]}
    support = defaultdict(_Support)
    covered_rows = _fitment(order, rows, cells, layouts, entities, owners, support)
    linked = "link_policy" in order["context"]
    for clause in order["clauses"]:
        if (
            clause["statement_scope"] != "CURRENT_ORDER"
            or clause["disposition"] != "PARSED"
            or (not clause["requirement_id"] and clause["kind"] != "DEMAND")
        ):
            continue
        device = entities[clause["subject_id"]]
        owner = clause["function_id"] or owners[device]
        refs = {clause["clause_id"], clause["source_span"]["block_id"], *clause["assertion_ids"]}
        _, _, _, native, origin_refs = origins[clause["subject_id"]]
        if linked and clause["function_id"] and native and native != owner:
            for disputed in (native, owner):
                support[disputed].disputed = True
                support[disputed].refs.update(refs, origin_refs)
        if owner not in CATALOG:
            continue
        basis = support[owner]
        basis.votes.add(bool(clause["requirement_id"]))
        basis.refs.update(refs)
        if not clause["requirement_id"]:
            basis.explicit_absence = True

    uncertain = set(ambiguous)
    for fact in order["facts"]:
        device = fact["subject_id"]
        basis = support[owners[device]]
        disputed = fact["value_state"] == "CONFLICT"
        if disputed:
            uncertain.add(device)
        wiring = (
            (device in basis.excluded or linked and basis.explicit_absence)
            and _connection(fact, owners[device], linked)
            and fact["value_state"] in {"KNOWN", "CONFLICT"}
        )
        if wiring or disputed and fact["property"] in {"Fitted", "Signed by", "Function ID"}:
            basis.refs.update(fact["assertion_ids"])
            basis.disputed = True

    roots = _indexed(order["root_demands"], "function_id")
    equal(sorted(roots), sorted(CATALOG), "Missing root assessment")
    expected = []
    conflicts = {}
    complete = _interpretation_complete(order)
    for owner in sorted(CATALOG):
        basis = support[owner]
        if basis.refs:
            require(len(basis.policies) <= 1, "Unregistered fitment row policies")
            expected.append(
                dict(
                    function_id=owner,
                    evidence_ids=sorted(basis.refs),
                    policy_id=next(iter(basis.policies), None),
                )
            )
        devices = {k for k, v in owners.items() if v == owner}
        covered = (
            bool(devices)
            and devices <= basis.excluded
            and devices.isdisjoint(uncertain)
            and complete
        )
        assessment = _assessment(owner, basis, covered)
        equal(roots[owner], assessment, f"Contradictory root for {owner}")
        if assessment["resolution"] == "CONFLICT":
            conflicts[owner] = basis.refs
    equal(order.get("demand_evidence", []), expected, "Wrong demand evidence or signed fitment row")
    return conflicts, covered_rows

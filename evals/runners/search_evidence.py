"""Reconcile search observations for the bounded, automatic Mica comparison.

The registered catalog has at most 96 revision combinations. Group their
common choice prefixes rather than invoking the production planner. There
are no resource claims, manual selections or rule exceptions in this study.
"""

from itertools import product

from evals.runners.disposition import family_reasons
from evals.runners.records import _identifier, equal, key, require
from evals.runners.references import CATALOG, encode


def triggered(source, choices, required):
    """One level of reviewed equality guards in the registered Mica library."""
    order = source["order"]
    for rule in source["knowledge"]["contents"]["rules"]["rules"]:
        action = rule["action"]
        if action["type"] != "REQUIRE_DEPENDENCY":
            continue
        parent = action["parent"]
        owner = parent["function_id"]
        if choices.get(owner) != parent["config_revision_id"]:
            continue
        condition = rule["condition"]
        require(owner in required and condition["op"] == "eq", "Unbound dependency parent")
        facts = [f for f in order["facts"] if f["property"] == condition["path"]]
        require(len(facts) == 1 and facts[0]["value_state"] == "KNOWN", "Unbound rule fact")
        (fact,) = facts
        require(
            any(
                i["instance_id"] == fact["subject_id"] and i["function_id"] == owner
                for i in order["instances"]
            ),
            "Rule fact belongs to another function",
        )
        if encode(fact["value"]) != encode(condition["value"]):
            continue
        yield rule, fact


def rule_proof(rule, fact):
    return sorted(
        [
            *fact["assertion_ids"],
            rule["source_block_id"],
            _identifier("RULE-FACT", rule["scope"], fact["fact_id"]),
        ]
    )


def _failed_checks(source, checks):
    """Use only witnessed failures. A revision omitted by retrieval has no proof."""
    failed = {c["id"] for item in checks.values() for c in item["checks"] if c["proven_failure"]}
    return {
        a["config_revision_id"]: {
            ref
            for c in a["checks"]
            if c["check_id"] in failed
            for ref in (c["check_id"], *c["evidence_ids"])
        }
        for group in source["preparation"]["assessments"].values()
        for a in group
    }


def _dependencies(source, chosen, roots, excluded, failures):
    """Distinguish a rule's empty revision domain from an excluded root demand."""
    demands = set(roots)
    proof, allowed = {}, {}
    for rule, fact in triggered(source, chosen, roots):
        action = rule["action"]
        child = action["function_id"]
        demands.add(child)
        proof.setdefault(child, set()).update(rule_proof(rule, fact))
        options = allowed.setdefault(child, set(CATALOG[child]))
        if action["allowed_configs"]:
            options.intersection_update(action["allowed_configs"])

    code = "DEPENDENCY_CONFLICT"
    conflicts = []
    order = source["order"]
    scope = order["context"]["rule_scope"]
    for owner, options in allowed.items():
        if owner in chosen:
            options.intersection_update([chosen[owner]])
        if any(not failures.get(r) for r in options):
            continue
        refs = proof[owner].copy()
        for revision in CATALOG[owner]:
            refs.update(failures.get(revision, ()))
        conflicts.append(
            dict(
                code=code,
                scope=scope,
                resolution_target=owner,
                issue_id=key([code, scope, owner, sorted(refs)]),
                evidence_ids=sorted(refs),
                severity="BLOCKING",
                message="Active hard constraints leave no compatible revision on this branch",
            )
        )
    snapshot = order["order_snapshot_id"]
    for owner in demands & excluded:
        conflicts.append(
            dict(
                code=code,
                scope=snapshot,
                resolution_target=owner,
                issue_id=_identifier(code, snapshot, owner, [owner]),
                evidence_ids=[owner],
                severity="BLOCKING",
                message="A required function is explicitly excluded.",
            )
        )
    return demands, conflicts


def _prefixes(source, checks, roots, families):
    excluded = {
        r["function_id"]
        for r in source["order"]["root_demands"]
        if r["demand_state"] == "NOT_REQUIRED"
    }
    # Include an empty option set once. An empty family stops only the
    # assignments on which that owner has actually become necessary.
    prefixes, proofs = {}, {}
    failures = _failed_checks(source, checks)
    options = [sorted(values) or [None] for values in families.values()]
    for group in product(*options):
        assignment = dict(zip(families, group, strict=True))
        path = ()
        while True:
            chosen = dict(path)
            demands, conflicts = _dependencies(source, chosen, roots, excluded, failures)
            pending = demands - chosen.keys()
            empty = {f for f in pending if not families[f]}
            if conflicts:
                proofs[path] = conflicts
                prefixes[path] = {(i["code"], i["resolution_target"]) for i in conflicts}
                break
            if empty:
                prefixes[path] = {
                    (code, f)
                    for f in empty
                    for code in family_reasons(source["preparation"], f, checks)
                }
                break
            if not pending:
                prefixes[path] = set()
                break
            prefixes[path] = None
            owner = min(pending, key=lambda f: (len(families[f]), f))
            path += ((owner, assignment[owner]),)
    return prefixes, proofs


def _preferences(path, checks):
    return sum(
        c["role"] == "PREFERENCE" and c["result"] == "PASS" and c["applicable"] is not False
        for _, revision in path
        for c in checks[revision]["checks"]
    )


def _rejection(path, failures):
    return dict(
        choices=[dict(function_id=f, config_revision_id=r) for f, r in path],
        reasons=sorted({code for code, _ in failures}),
        affected_functions=sorted({f for _, f in failures}),
    )


def reconcile_prefixes(source, checks, roots, families):
    plan, prep = source["plan"], source["preparation"]
    search = plan["search"]
    visits = search["nodes_visited"]
    # Preparation can prevent the search from starting. A completed
    # traversal of a partial fixed pool must still account for every visit.
    tree, proofs = _prefixes(source, checks, roots, families) if visits else ({}, {})
    exhausted = search["budget_exhausted"]
    require(visits <= len(tree) and (exhausted or visits == len(tree)), "Unaccounted search node")
    rejected, findings, feasible = [], set(), {}
    conflicts = {}
    # Lexicographic prefix order is depth-first, with ascending revisions
    # at the single branching owner of each node.
    for path in sorted(tree)[:visits]:
        reasons = tree[path]
        if reasons is None:
            continue
        if reasons:
            rejected.append(_rejection(path, reasons))
            findings.update(reasons)
            conflicts.update((i["issue_id"], i) for i in proofs.get(path, []))
        else:
            feasible[path] = _preferences(path, checks)
    equal(plan["rejected_branches"], rejected, "Different rejection path or reason")
    best = max(feasible.values(), default=None)
    winners = [p for p, score in feasible.items() if score == best]
    equal(plan["best_plan_count"], len(winners), "Unsupported number of optimal leaves")
    shared = set(winners[0]) if winners else set()
    if not exhausted:
        for path in winners:
            shared.intersection_update(path)
    selection = dict(shared)
    participants = {a["function_id"] for a in prep["allocations"]}
    if not participants <= selection.keys():
        for owner in participants:
            selection.pop(owner, None)
    active = roots | {
        rule["action"]["function_id"] for rule, _ in triggered(source, selection, roots)
    }
    equal(
        plan["selections"],
        {f: r for f, r in selection.items() if f in active},
        "Different consensus of feasible leaves",
    )
    codes = {
        "UNCOVERED_REQUIREMENT",
        "SAME_FUNCTION_COMPOSITION_FORBIDDEN",
        "DEPENDENCY_CONFLICT",
        "UNKNOWN_REQUIRED_FIELD",
    }
    expected = set() if winners else findings
    for layer in (plan, source["report"]):
        equal(
            sorted([i for i in layer["issues"] if i["code"] == "DEPENDENCY_CONFLICT"], key=encode),
            [] if winners else sorted(conflicts.values(), key=encode),
            "Unsubstantiated dependency conflict",
        )
        actual = {
            (i["code"], i["resolution_target"])
            for i in layer["issues"]
            if i["code"] in codes
            and i["resolution_target"] in families
            and (i["code"] != "UNKNOWN_REQUIRED_FIELD" or i["resolution_target"] in active)
        }
        equal(sorted(actual), sorted(expected), "Unaccounted family disposition")

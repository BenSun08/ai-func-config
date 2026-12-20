"""Reconcile search observations for the bounded, automatic Mica comparison.

The registered catalog has at most 96 revision combinations. Group their
common choice prefixes rather than invoking the production planner. There
are no physical resource claims, manual choices or rule exceptions.
The two registered signal ports require explicit permission to connect.
"""

from itertools import product

from evals.runners.disposition import blocker, family_reasons, family_refs
from evals.runners.records import _identifier, equal, key, require
from evals.runners.references import CATALOG, encode


def _operand(source, owner, path):
    """A registered scalar must be unique across devices, even for equal readings."""
    order = source["order"]
    facts = [f for f in order["facts"] if f["property"] == path]
    if len(facts) != 1:
        return None
    (fact,) = facts
    packet = source["preparation"]["packets"][owner]["context"]
    if any(i["severity"] == "BLOCKING" for i in packet["issues"]):
        return None
    if not any(
        i["instance_id"] == fact["subject_id"] and i["function_id"] == owner
        for i in order["instances"]
    ):
        return None
    # Native replay has already reconstructed the scoped assertion
    # groups and compared every packet with the original order.
    require(fact in packet["facts"] and fact["assertion_ids"], "Missing rule source")
    return fact


def _guards(source, choices, required):
    """Return each active parent, its available fact and three-valued result."""
    for rule in source["knowledge"]["contents"]["rules"]["rules"]:
        action = rule["action"]
        if action["type"] != "REQUIRE_DEPENDENCY":
            continue
        parent = action["parent"]
        owner = parent["function_id"]
        if choices.get(owner) != parent["config_revision_id"]:
            continue
        condition = rule["condition"]
        require(
            owner in required
            and condition["op"] == "eq"
            and condition["path"] == "count_once"
            and rule["priority_category"] == "HARD",
            "Unbound dependency parent",
        )
        fact = _operand(source, owner, condition["path"])
        truth = None
        if fact and fact["value_state"] == "KNOWN" and type(fact["value"]) is bool:
            truth = fact["value"] is condition["value"]
        yield rule, fact, truth


def triggered(source, choices, required):
    """A selected parent cannot come from an unresolved branch."""
    for rule, fact, truth in _guards(source, choices, required):
        require(truth is not None, "Selected parent with unresolved rule condition")
        if truth:
            yield rule, fact


def rule_proof(rule, fact):
    return sorted(
        [
            *fact["assertion_ids"],
            rule["source_block_id"],
            _identifier("RULE-FACT", rule["scope"], fact["fact_id"]),
        ]
    )


def _unknown_guard(rule, fact):
    scope, target = rule["scope"], rule["rule_revision_id"]
    refs = rule_proof(rule, fact) if fact else [rule["source_block_id"]]
    code = "UNKNOWN_REQUIRED_FIELD"
    return dict(
        code=code,
        scope=scope,
        resolution_target=target,
        issue_id=key([code, scope, target, refs]),
        evidence_ids=refs,
        severity="BLOCKING",
        message=f"Resolve {rule['condition']['path']} for {target}",
    )


def _shared_signal(source, chosen):
    """The two Mica ports need an allocated connection, even with a rule edge."""
    knowledge = source["knowledge"]
    ports = [
        (revision["function_id"], port)
        for revision in knowledge["config_revisions"]
        if chosen.get(revision["function_id"]) == revision["config_revision_id"]
        for port in revision.get("ports", [])
    ]
    if len(ports) < 2:
        return []
    require(len(ports) == 2, "Unexpected Mica port inventory")
    [(producer, out)] = [p for p in ports if p[1]["direction"] == "OUT"]
    [(consumer, inp)] = [p for p in ports if p[1]["direction"] == "IN"]
    signal = out["signal_identity"]
    equal(inp["signal_identity"], signal, "Unexpected signal pair")
    allocated = {a["template_revision_id"] for a in source["preparation"]["allocations"]}
    connection = (producer, out["name"], consumer, inp["name"], signal)
    if any(
        (c["producer"], c["output"], c["consumer"], c["input"], c["signal_identity"]) == connection
        for template in knowledge["contents"]["compositions"]
        if template["template_revision_id"] in allocated
        for c in template["connections"]
    ):
        return []
    refs = [chosen[producer], chosen[consumer], *out["evidence_ids"], *inp["evidence_ids"]]
    return [
        blocker(
            source["order"]["order_snapshot_id"],
            "RESOURCE_CONFLICT",
            signal,
            refs,
            "Shared signals require explicit permissions or a verified connection.",
        )
    ]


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


def _negative_claims(order):
    """Use the roots and citations already verified against the native rows."""
    support = {d["function_id"]: d["evidence_ids"] for d in order.get("demand_evidence", [])}
    negatives = {}
    for root in order["root_demands"]:
        owner = root["function_id"]
        refs = support.get(owner)
        if root["demand_state"] == "NOT_REQUIRED":
            require(refs, "Missing signed exclusion evidence")
            negatives[owner] = ({owner, *refs}, "A required function is explicitly excluded.")
        elif (
            refs
            and "link_policy" in order["context"]
            and root["demand_state"] == "UNDETERMINED"
            and root["resolution"] == "NEEDS_EVIDENCE"
        ):
            # A positive would be required or disputed. Silence has no citations.
            negatives[owner] = (
                set(refs),
                "Resolve the negative claim against this active rule requirement.",
            )
    return negatives


def _dependencies(source, chosen, roots, negatives, failures):
    """Distinguish a rule's empty revision domain from a current negative claim."""
    demands = set(roots)
    proof, revisions, allowed = {}, {}, {}
    conflicts = _shared_signal(source, chosen)
    for rule, fact, truth in _guards(source, chosen, roots):
        if truth is None:
            conflicts.append(_unknown_guard(rule, fact))
        if not truth:
            continue
        action = rule["action"]
        child = action["function_id"]
        demands.add(child)
        proof.setdefault(child, set()).update(rule_proof(rule, fact))
        revisions.setdefault(child, set()).add(rule["rule_revision_id"])
        options = allowed.setdefault(child, set(CATALOG[child]))
        if action["allowed_configs"]:
            options.intersection_update(action["allowed_configs"])

    code = "DEPENDENCY_CONFLICT"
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
    # Only an activated rule can contradict a negative on a visited branch.
    # Its revision ID belongs to the order conflict, not the rule-domain proof.
    for owner in proof.keys() & negatives.keys():
        refs, message = negatives[owner]
        evidence = refs | proof[owner] | revisions[owner]
        conflicts.append(blocker(order["order_snapshot_id"], code, owner, evidence, message))
    return demands, conflicts


def _prefixes(source, checks, roots, families):
    negatives = _negative_claims(source["order"])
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
            demands, conflicts = _dependencies(source, chosen, roots, negatives, failures)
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
        affected_functions=sorted({f for _, f in failures if f in CATALOG}),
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
    # verify_disposition has already proved the preparation findings against
    # the composition requests. They prevent even the first search visit.
    expected_conflicts = [i for i in prep["issues"] if i["code"] == "DEPENDENCY_CONFLICT"]
    require(not expected_conflicts or visits == 0, "Searched despite a composition conflict")
    expected = []
    if not winners:
        for item in conflicts.values():
            if item["code"] == "DEPENDENCY_CONFLICT":
                expected_conflicts.append(item)
            else:
                expected.append(item)
    for layer in (plan, source["report"]):
        equal(
            sorted([i for i in layer["issues"] if i["code"] == "DEPENDENCY_CONFLICT"], key=encode),
            sorted(expected_conflicts, key=encode),
            "Unsubstantiated dependency conflict",
        )
    # A report inherits the planner's findings. Check their complete origin
    # here before they can be treated as evidence by validation.
    snapshot = source["order"]["order_snapshot_id"]
    if not winners:
        for code, owner in findings:
            if code == "DEPENDENCY_CONFLICT" or owner not in CATALOG:
                continue
            message = {
                "UNCOVERED_REQUIREMENT": (
                    f"No independently verified alternative covers all requirements for {owner}."
                ),
                "SAME_FUNCTION_COMPOSITION_FORBIDDEN": (
                    "Alternatives cover different hard conditions. "
                    "Require one complete alternative."
                ),
                "UNKNOWN_REQUIRED_FIELD": (
                    "Resolve the missing or unverifiable conditions for this function."
                ),
            }[code]
            expected.append(blocker(snapshot, code, owner, family_refs(prep, owner), message))
    ambiguous = {f for path in winners for f, r in path if (f, r) not in shared}
    for root in source["order"]["root_demands"]:
        owner = root["function_id"]
        if owner in plan["selections"]:
            continue
        if search["complete"] and owner in ambiguous:
            expected.append(
                blocker(
                    snapshot,
                    "AMBIGUOUS_CHOICE",
                    owner,
                    set(CATALOG[owner]) & checks.keys(),
                    f"Which globally feasible alternative should be used for {owner}?",
                )
            )
        elif root["demand_state"] == "UNDETERMINED" and owner not in active:
            packet = prep["packets"].get(owner)
            if packet and packet["context"]["instances"]:
                expected.append(
                    blocker(
                        snapshot,
                        "UNKNOWN_REQUIRED_FIELD",
                        owner,
                        [d["instance_id"] for d in packet["context"]["instances"]],
                        f"Confirm applicability of {owner} for this order.",
                    )
                )
    inherited = {i["issue_id"] for i in prep["issues"]}
    # Dependency proofs above and the selection timeout in verify_disposition
    # have already been compared in full, including the absence of extras.
    actual = [
        i
        for i in plan["issues"]
        if i["issue_id"] not in inherited
        and i["code"] not in {"DEPENDENCY_CONFLICT", "SEARCH_LIMIT_REACHED"}
    ]
    equal(
        sorted(actual, key=encode), sorted(expected, key=encode), "Unaccounted family disposition"
    )

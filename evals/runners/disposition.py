"""Bind blocking issues and search completion to the frozen Mica evidence."""

from evals.runners.records import _identifier, _indexed, equal, key, require

_TABLE = {"MULTIPLE_CONFIGS_FOR_FUNCTION", "SUBMISSION_REVIEW_REQUIRED"}
_STOP = _TABLE | {
    "SOURCE_REPLAY_MISMATCH",
    "UNVERIFIED_ORDER_SCOPE",
    "MISSING_ASSESSMENT_CONTEXT",
    "MISSING_RULE_CONTEXT",
    "UNSUPPORTED_COMPOSITION",
    "PREPARATION_LIMIT_REACHED",
}


_RETRIEVAL = {
    "MISSING_ASSESSMENT_CONTEXT",
    "PREPARATION_LIMIT_REACHED",
    "INCOMPLETE_CANDIDATE_POOL",
    "REPLAY_ONLY",
}


def _retrieval_rejections(receipt):
    """Derive stops from the witnessed searches, independently of the reported disposition."""
    trace = receipt["trace"]
    confirmed = set(trace["confirmed_function_ids"])
    # A complete confirmed family repairs a short row hit list. A tentative
    # dependency packet alone does not confirm ownership of that row.
    unresolved = any(
        not q["search"]["complete"] and q.get("resolved_owner") not in confirmed
        for q in trace["queries"]
    ) or any(not s["complete"] for s in trace.get("explorations", {}).values())
    rejected = []
    if unresolved:
        rejected.append(("MISSING_ASSESSMENT_CONTEXT", "preparation", ["unresolved-retrieval"]))
    if receipt["pool"] is not None:
        rejected.append(("REPLAY_ONLY", "pool", sorted(receipt["pool"])))
    if receipt["missing"]:
        rejected.append(("INCOMPLETE_CANDIDATE_POOL", "pool", sorted(receipt["missing"])))
    # The registered preparation budget covers the entire frozen library.
    return sorted(rejected)


def _source_rejections(order):
    """A duplicate raw row cannot disappear behind a collapsed selection map."""
    rejected = []
    for table in order["context"].get("selection_sources", []):
        doc = table["document"]["document_id"]
        seen = set()
        for row in table["rows"]:
            owner = row["function_id"]
            if owner in seen:
                rejected.append(("MULTIPLE_CONFIGS_FOR_FUNCTION", owner, [doc]))
                break
            seen.add(owner)
        else:
            if table["scope"] == "SUBMITTED":
                rejected.append(("SUBMISSION_REVIEW_REQUIRED", doc, [doc]))
    return sorted(rejected)


def _family_refs(preparation, issue):
    packet = preparation["packets"][issue["resolution_target"]]
    checked = preparation["assessments"][key(packet["context"])]
    refs = {r["requirement_id"] for r in packet["context"]["requirements"] + packet["obligations"]}
    refs.update(
        c["check_id"] for a in checked for c in a["checks"] if c["outcome"] in {"FAIL", "UNKNOWN"}
    )
    equal(issue["evidence_ids"], sorted(refs), "Unbound failed family evidence")


def family_reasons(preparation, owner, checks):
    """Which issues must a zero-option family contribute to the terminal node?"""
    packet = preparation["packets"][owner]
    checked = preparation["assessments"][key(packet["context"])]
    reasons = {"UNCOVERED_REQUIREMENT"}
    if not checked or not all(
        any(c["proven_failure"] for c in checks[a["config_revision_id"]]["checks"]) for a in checked
    ):
        return reasons | {"UNKNOWN_REQUIRED_FIELD"}
    failures = {}
    passes = {}
    for a in checked:
        failed, passed = set(), set()
        for c in a["checks"]:
            if c.get("decision_role", "REQUIRED_CONDITION") != "REQUIRED_CONDITION":
                continue
            if c.get("operands") and c["evidence_ids"] and c["applicable"] is True:
                if c["outcome"] == "FAIL":
                    failed.add(c["operands"]["target"])
                if c["outcome"] == "PASS":
                    passed.add(c["operands"]["target"])
        failures[a["config_revision_id"]] = failed
        passes[a["config_revision_id"]] = passed - failed
    if any(
        failures[a] & passes[b] and failures[b] & passes[a]
        for a in failures
        for b in failures
        if a != b
    ):
        reasons.add("SAME_FUNCTION_COMPOSITION_FORBIDDEN")
    return reasons


def _applicability(plan, report):
    # Even a correct abstention needs its own outstanding question.
    expected = []
    for assessment in plan["assessments"]:
        owner = assessment["function_id"]
        demand = assessment["demand_state"]
        if demand == "UNDETERMINED":
            expected.append(("DEMAND_UNDETERMINED", owner, [owner]))
        elif demand == "REQUIRED" and owner not in plan["selections"]:
            expected.append(("MISSING_REQUIRED_SELECTION", owner, [owner]))
    equal(
        sorted(
            (i["code"], i["resolution_target"], i["evidence_ids"])
            for i in report["issues"]
            if i["code"] in {"DEMAND_UNDETERMINED", "MISSING_REQUIRED_SELECTION"}
        ),
        sorted(expected),
        "Incomplete or misdirected applicability issues",
    )


def verify_disposition(receipt):
    source = receipt["source"]
    order, prep, plan, report = (source[k] for k in ("order", "preparation", "plan", "report"))
    snapshot = order["order_snapshot_id"]
    blockers = [i for i in order["issues"] if i["severity"] == "BLOCKING"]
    equal(order["unresolved_items"], [i["issue_id"] for i in blockers], "Lost unresolved source")
    equal(
        order.get("clarifications", []),
        [
            dict(
                issue_id=i["issue_id"],
                target=i["resolution_target"],
                question=i["message"],
                evidence_ids=i["evidence_ids"],
            )
            for i in blockers
        ],
        "Unbound clarification",
    )
    raw = _source_rejections(order)
    retrieval = _retrieval_rejections(receipt)
    search = plan["search"]
    timeout = _identifier("SEARCH_LIMIT_REACHED", snapshot, "selection", [])
    prior = {}
    for layer in (order, prep, plan, report):
        issues = _indexed(layer["issues"], "issue_id")
        for ref, old in prior.items():
            expected = old
            if layer is report and ref == timeout and search["budget_exhausted"]:
                # The validator emits its own finding under the same selection ID.
                # All other fields must match, including the empty evidence list.
                equal(
                    old["message"],
                    "The search limit was reached. Preference optimality is unproven.",
                    "Unexpected selection timeout",
                )
                expected = dict(old, message="Exhausted selection budget.")
            equal(issues.get(ref), expected, "Source blocker lost or changed")
        for ref, i in issues.items():
            refs = sorted(set(i["evidence_ids"]))
            # Rule failures retain the rule scope and canonical hash. The
            # prefix ledger verifies their exact origin and all references.
            scope = snapshot
            if (
                (layer is plan or layer is report)
                and i["code"] == "DEPENDENCY_CONFLICT"
                and i["scope"] == order["context"]["rule_scope"]
            ):
                scope = order["context"]["rule_scope"]
            equal(
                [i["scope"], i["severity"], i["evidence_ids"]],
                [scope, "BLOCKING", refs],
                "Wrong issue scope",
            )
            equal(
                ref,
                _identifier(i["code"], snapshot, i["resolution_target"], refs)
                if scope == snapshot
                else key([i["code"], scope, i["resolution_target"], refs]),
                "Wrong blocker identity",
            )
        equal(
            sorted(
                (i["code"], i["resolution_target"], i["evidence_ids"])
                for i in layer["issues"]
                if i["code"] in _TABLE
            ),
            raw,
            "Unaccounted original decision rows",
        )
        equal(
            sorted(
                (i["code"], i["resolution_target"], i["evidence_ids"])
                for i in layer["issues"]
                if i["code"] in _RETRIEVAL
            ),
            [] if layer is order else retrieval,
            "Unsubstantiated retrieval disposition",
        )
        prior = issues
    _applicability(plan, report)
    demands = {a["function_id"]: a["demand_state"] for a in plan["assessments"]}
    for i in report["issues"]:
        owner = i["resolution_target"]
        if i["code"] == "SAME_FUNCTION_COMPOSITION_FORBIDDEN" or (
            i["code"] == "UNCOVERED_REQUIREMENT" and owner in demands
        ):
            require(owner in prep["packets"], "Unassessed failed family")
            _family_refs(prep, i)
        elif i["code"] == "UNKNOWN_REQUIRED_FIELD" and owner in demands:
            if demands[owner] == "UNDETERMINED":
                context = prep["packets"][owner]["context"]
                equal(
                    i["evidence_ids"],
                    sorted(d["instance_id"] for d in context["instances"]),
                    "Missing device applicability evidence",
                )
            else:
                _family_refs(prep, i)
    codes = {i["code"] for i in prep["issues"]}
    blocked = bool(_STOP & codes)
    equal(
        prep["completeness"]["complete"],
        not (blocked or receipt["missing"]),
        "Unsupported preparation status",
    )
    if blocked:
        equal(
            [search["nodes_visited"], search["budget_exhausted"], search["complete"]],
            [0, False, False],
            "Searched despite an unresolved prerequisite",
        )
    else:
        # The deadline is checked before entering the root as well as after visiting it.
        require(
            search["nodes_visited"] > 0
            or (
                search["budget_exhausted"]
                and any(finding["issue_id"] == timeout for finding in plan["issues"])
            ),
            "Search without an observed node",
        )


def verify_validation_issues(source):
    """Only validation can add these findings after the original decisions are sealed."""
    order, prep, plan, report = (source[k] for k in ("order", "preparation", "plan", "report"))
    inherited = {i["issue_id"] for i in plan["issues"]}
    # Even a blocked plan must agree with its independent replay. A deliberate
    # removal in the marginal control has a separate report and separate check.
    incompatible = {
        "SNAPSHOT_MISMATCH",
        "CONFIG_FUNCTION_MISMATCH",
        "UNKNOWN_CONFIG_REVISION",
        "SOURCE_REPLAY_MISMATCH",
        "ASSESSMENT_MISMATCH",
        "DEPENDENCY_REPLAY_MISMATCH",
        "COVERAGE_REPLAY_MISMATCH",
        "REVIEW_CHOICE_MISMATCH",
        "UNVERIFIED_REVIEW",
        "INELIGIBLE_SELECTION",
        "EXCLUDED_FUNCTION_SELECTED",
        "UNJUSTIFIED_SELECTION",
    }
    expected = set()

    def add(code, target, refs=()):
        expected.add(_identifier(code, order["order_snapshot_id"], target, sorted(set(refs))))

    # _applicability has already established these questions and their exact sources.
    expected.update(
        i["issue_id"]
        for i in report["issues"]
        if i["code"] in {"DEMAND_UNDETERMINED", "MISSING_REQUIRED_SELECTION"}
    )
    for residual in order.get("residual_demands", []):
        ref = residual["clause_id"]
        add("RESIDUAL_DEMAND", ref, [ref])
    covered = {c["requirement_id"] for c in plan["coverage_claims"]}
    for req in order["requirements"]:
        if req["requirement_id"] not in covered:
            add("UNCOVERED_REQUIREMENT", req["requirement_id"], req["source_assertion_ids"])
    if not prep["completeness"]["complete"]:
        add("INCOMPLETE_PREPARATION", "preparation", prep["pending_function_ids"])
    search = plan["search"]
    chosen = plan["selections"]
    if not (
        search["complete"]
        and plan["best_plan_count"] == 1
        and search["nodes_visited"] > len(chosen)
    ):
        add("INCOMPLETE_SELECTION", "selection")
    if search["budget_exhausted"]:
        add("SEARCH_LIMIT_REACHED", "selection")

    # With a missing participant the trace stops before interface checks.
    # Use the request, excluding additional interface evidence from allocation.
    requests = _indexed(order["requirements"], "requirement_id")
    catalog = _indexed(source["knowledge"]["config_revisions"], "config_revision_id")
    templates = _indexed(source["knowledge"]["contents"]["compositions"], "template_revision_id")
    for ref in {a["template_revision_id"] for a in prep["allocations"]}:
        participants = set(templates[ref]["participants"])
        if participants <= chosen.keys():
            continue
        evidence = {ref}
        for a in prep["allocations"]:
            if a["template_revision_id"] == ref:
                evidence.update(requests[a["requirement_id"]]["source_assertion_ids"])
        for owner in participants & chosen.keys():
            revision = catalog[chosen[owner]]
            evidence.update(revision["source_block_ids"])
            evidence.update(revision.get("parent_block_ids", []))
        add("UNSUPPORTED_COMPOSITION", ref, evidence)

    if (
        not inherited
        and not expected
        and any(i["code"] == "SEARCH_LIMIT_REACHED" for i in report["issues"])
    ):
        # The independent search may time out when challenging an otherwise
        # clean proposal. Keep that genuine failure for the judge to score.
        add("SEARCH_LIMIT_REACHED", "verification")
    actual = {i["issue_id"] for i in report["issues"]}
    require(
        not incompatible.intersection(i["code"] for i in report["issues"]),
        "Contradictory validation issue",
    )
    equal(sorted(actual), sorted(inherited | expected), "Unexpected or missing validation issue")

"""Bind blocking issues and search completion to the frozen Mica evidence."""

from collections import defaultdict

from evals.runners.composition_evidence import inventory
from evals.runners.local_evidence import assignments
from evals.runners.records import _identifier, _indexed, equal, key, require
from evals.runners.references import encode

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
    "MISSING_ASSESSMENT_CONTEXT": "Restore the missing family, rule or search context.",
    "INCOMPLETE_CANDIDATE_POOL": "The raw hits omit family members or potential dependencies.",
    "REPLAY_ONLY": "A diagnostic row-pool replay cannot authorize a business decision.",
}


def blocker(snapshot, code, target, evidence, message):
    refs = sorted(set(evidence))
    return dict(
        issue_id=_identifier(code, snapshot, target, refs),
        code=code,
        scope=snapshot,
        evidence_ids=refs,
        message=message,
        resolution_target=target,
        severity="BLOCKING",
    )


# comparison.measure binds this value to the recorded software before
# examining any issues. Only the first build lacks joint field questions.
_FIRST_RUNTIME = "10edbf2c198e511e5df2f1747ed514a0c3b60156b749d05083474df48be9488d"
_FIELD = "ALLOCATION_FIELD_CONFLICT"


def _joint_clarifications(receipt):
    """Use the verified operands and native clauses, including assessed exclusions."""
    if receipt["runtime_sha256"] == _FIRST_RUNTIME:
        return
    source = receipt["source"]
    order, prep = source["order"], source["preparation"]
    if not prep["allocations"]:
        return
    for owner, allocation in sorted(assignments(source).items()):
        context = prep["packets"][owner]["context"]
        checks = defaultdict(set)
        for candidate in prep["assessments"][key(context)]:
            for check in candidate["checks"]:
                pair = check.get("operands")
                if check["method"] == "EXACT_FIELD" and pair and pair["order_state"] == "CONFLICT":
                    checks[check["instance_id"], pair["target"]].add(check["check_id"])
        for fact in context["facts"]:
            name = fact["property"]
            matches = checks.get((fact["subject_id"], name))
            if not matches or name not in allocation.fields or fact["value_state"] != "KNOWN":
                continue
            direct, required = encode(fact["value"]), encode(allocation.fields[name])
            if direct == required:
                continue
            refs = allocation.evidence.union(fact["assertion_ids"])
            spans = {
                c["clause_id"]
                for c in order["clauses"]
                if c["statement_scope"] == "CURRENT_ORDER" and refs.intersection(c["assertion_ids"])
            }
            participants = ", ".join(sorted(allocation.template["participants"]))
            template = allocation.template["template_revision_id"]
            yield blocker(
                order["order_snapshot_id"],
                _FIELD,
                owner,
                refs.union(matches, spans, {fact["fact_id"], allocation.request}),
                f"Which value should {owner}.{name} use? The order specifies {direct.decode()}. "
                f"The joint request for {participants} requires {required.decode()} under "
                f"{template}. Check the current interface and correct the order value "
                "or the joint request.",
            )


def _retrieval_rejections(receipt, disputed):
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
    missing = {"unresolved-retrieval"} if unresolved else set()
    # The observation audit verifies these projections before disposition.
    # An exclusion needs a proven failure somewhere on the checked revision.
    # A conflict on its only mismatched field can leave it unproven.
    checked = receipt["observed"]["checks"]
    for owner, packet in receipt["source"]["preparation"]["packets"].items():
        for exclusion in packet["candidates"].get("exclusions", []):
            rev = exclusion["candidate"]["config_revision_id"]
            if rev in checked and not any(c["proven_failure"] for c in checked[rev]["checks"]):
                missing.add(owner)
    messages = _RETRIEVAL.copy()
    if missing.intersection(disputed):
        messages["MISSING_ASSESSMENT_CONTEXT"] = (
            "Resolve the allocated field conflicts, then recheck the exclusions "
            "and any incomplete retrieval."
        )
    if missing:
        rejected.append(("MISSING_ASSESSMENT_CONTEXT", "preparation", sorted(missing)))
    if receipt["pool"] is not None:
        rejected.append(("REPLAY_ONLY", "pool", sorted(receipt["pool"])))
    if receipt["missing"]:
        rejected.append(("INCOMPLETE_CANDIDATE_POOL", "pool", sorted(receipt["missing"])))
    # The registered preparation budget covers the entire frozen library.
    snapshot = receipt["source"]["order"]["order_snapshot_id"]
    return _indexed(
        [blocker(snapshot, code, target, refs, messages[code]) for code, target, refs in rejected],
        "issue_id",
    )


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


def family_refs(preparation, owner):
    packet = preparation["packets"][owner]
    checked = preparation["assessments"][key(packet["context"])]
    refs = {r["requirement_id"] for r in packet["context"]["requirements"] + packet["obligations"]}
    refs.update(
        c["check_id"] for a in checked for c in a["checks"] if c["outcome"] in {"FAIL", "UNKNOWN"}
    )
    return sorted(refs)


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
    questions = list(_joint_clarifications(receipt))
    retrieval = _retrieval_rejections(receipt, {i["resolution_target"] for i in questions})
    _, rejected = inventory(source)
    compositions = _indexed([blocker(snapshot, *item) for item in rejected], "issue_id")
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
                expected = dict(old, message="Exhausted selection budget.")
            equal(issues.get(ref), expected, "Source blocker lost or changed")
        for ref, i in issues.items():
            refs = sorted(set(i["evidence_ids"]))
            # Rule failures retain the rule scope and canonical hash. The
            # prefix ledger verifies their exact origin and all references.
            scope = snapshot
            if (
                (layer is plan or layer is report)
                and i["code"] in {"DEPENDENCY_CONFLICT", "UNKNOWN_REQUIRED_FIELD"}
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
        if layer is prep:
            added = {ref: i for ref, i in issues.items() if ref not in prior}
            equal(
                {
                    ref: i
                    for ref, i in added.items()
                    if i["code"] in {"UNSUPPORTED_COMPOSITION", "DEPENDENCY_CONFLICT"}
                },
                compositions,
                "Unsubstantiated composition disposition",
            )
            equal(
                [i for i in layer["issues"] if i["code"] == _FIELD],
                questions,
                "Unsubstantiated joint clarification",
            )
            equal(
                {
                    ref: i
                    for ref, i in added.items()
                    if ref not in compositions and i["code"] != _FIELD
                },
                retrieval,
                "Unsubstantiated retrieval disposition",
            )
        if layer is plan:
            limit = blocker(
                snapshot,
                "SEARCH_LIMIT_REACHED",
                "selection",
                [],
                "The search limit was reached. Preference optimality is unproven.",
            )
            equal(
                [i for i in layer["issues"] if i["code"] == "SEARCH_LIMIT_REACHED"],
                [limit] if search["budget_exhausted"] else [],
                "Unexpected selection timeout or missing search limit",
            )
        prior = issues
    _applicability(plan, report)
    codes = {i["code"] for i in prep["issues"]}
    blocked = bool(compositions or _STOP & codes)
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
    expected = {}

    def add(code, target, refs, message):
        issue = blocker(order["order_snapshot_id"], code, target, refs, message)
        expected[issue["issue_id"]] = issue

    for a in plan["assessments"]:
        owner = a["function_id"]
        if a["demand_state"] == "UNDETERMINED":
            add("DEMAND_UNDETERMINED", owner, [owner], f"Resolve applicability of {owner}.")
        elif a["demand_state"] == "REQUIRED" and owner not in plan["selections"]:
            add(
                "MISSING_REQUIRED_SELECTION",
                owner,
                [owner],
                "A mandatory function has no selection.",
            )
    for residual in order.get("residual_demands", []):
        ref = residual["clause_id"]
        add("RESIDUAL_DEMAND", ref, [ref], "Resolve the original source clause.")
    covered = {c["requirement_id"] for c in plan["coverage_claims"]}
    for req in order["requirements"]:
        if req["requirement_id"] not in covered:
            add(
                "UNCOVERED_REQUIREMENT",
                req["requirement_id"],
                req["source_assertion_ids"],
                "At least one original requirement is unsupported.",
            )
    if not prep["completeness"]["complete"]:
        add(
            "INCOMPLETE_PREPARATION",
            "preparation",
            prep["pending_function_ids"],
            "Preparation does not replay in full against the pinned inputs.",
        )
    search = plan["search"]
    chosen = plan["selections"]
    if not (
        search["complete"]
        and plan["best_plan_count"] == 1
        and search["nodes_visited"] > len(chosen)
    ):
        add(
            "INCOMPLETE_SELECTION",
            "selection",
            [],
            "The proposal lacks a uniquely justified complete selection.",
        )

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
        add(
            "UNSUPPORTED_COMPOSITION",
            ref,
            evidence,
            "The connected selection does not establish the complete required behavior.",
        )

    if (
        not inherited
        and not expected
        and any(i["code"] == "SEARCH_LIMIT_REACHED" for i in report["issues"])
    ):
        # The independent search may time out when challenging an otherwise
        # clean proposal. Keep that genuine failure for the judge to score.
        message = report["issues"][0]["message"]
        require(
            message
            in (
                "Automatic choice could not be independently confirmed within budget.",
                "Independent verification exceeded its time budget.",
            ),
            "Unexpected verification timeout validation issue",
        )
        add("SEARCH_LIMIT_REACHED", "verification", [], message)
    actual = {i["issue_id"]: i for i in report["issues"] if i["issue_id"] not in inherited}
    require(
        not incompatible.intersection(i["code"] for i in report["issues"]),
        "Contradictory validation issue",
    )
    equal(actual, expected, "Unexpected or missing validation issue")

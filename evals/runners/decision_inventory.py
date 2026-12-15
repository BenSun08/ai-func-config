"""Check the initial offline decision against the measured order and candidate ledger."""

from evals.runners.records import _identifier, _indexed, equal, key, require
from evals.runners.references import CATALOG, encode, read_json

# Reviewed Mica v1 registry. All twenty layout-scoped aliases and five
# fit policies are material even if a particular order does not use them.
REGISTRY = "sha256:2ae26702f8c1f3e6c51769243bf8d46940d494945aeb279855016fea69478340"


def _registered_context(receipt):
    order = receipt["source"]["order"]
    context = order["context"]
    equal(key(order["registry"]), REGISTRY, "Different reviewed identity registry")
    equal(receipt["components"]["catalog_date"], "2026-01-01", "Unregistered catalog date")
    # Decision sources and versioned link policy have independent origin checks.
    equal(
        {k: v for k, v in context.items() if k not in {"selection_sources", "link_policy"}},
        dict(
            schema_version="1.0",
            order_snapshot_id=order["order_snapshot_id"],
            language_profile="mica-v1",
            rule_scope="mica",
            rule_as_of=receipt["components"]["catalog_date"],
            signal_ids=[],
            baselines=[],
            catalog_function_ids=sorted(CATALOG),
        ),
        "Changed registered Mica context",
    )


def _initial_revision(source):
    decision = source["decision"]
    payload = decision["payload"]
    context = source["order"]["context"]
    # Even a workbook describing a previous proposal is an input to a fresh
    # measurement. No edit, human review or lifecycle field belongs to this run.
    require("review" not in context, "Unexpected review in automatic experiment")
    equal(context["order_snapshot_id"], payload["order_snapshot_id"], "Different order context")
    for item in (
        decision,
        payload,
        context,
        *(source[k] for k in ("order", "knowledge", "preparation", "plan", "report")),
    ):
        equal(item.get("schema_version"), "1.0", "Different decision schema")
    require(
        set(decision) == {"decision_revision_id", "payload", "payload_hash", "schema_version"},
        "Unexpected revision envelope",
    )
    equal(
        {
            k: v
            for k, v in payload.items()
            if k not in {"facts", "issues", "selections", "assessments", "evidence_ids"}
        },
        dict(
            schema_version="1.0",
            order_snapshot_id=source["order"]["order_snapshot_id"],
            knowledge_snapshot_id=source["knowledge"]["snapshot_id"],
            input_generation=0,
            parent_revision_id=None,
        ),
        "Invalid automatic decision identity",
    )
    for field, identifier in (("facts", "fact_id"), ("issues", "issue_id")):
        ids = [row[identifier] for row in payload[field]]
        equal(ids, sorted(ids), "Noncanonical payload inventory")


def _signed_fitment(order, owner, basis):
    policies = _indexed(order["registry"]["completeness_policies"], "policy_id")
    policy = policies.get(basis.get("policy_id"))
    refs = set(basis["evidence_ids"])
    require(
        policy and policy["function_id"] == owner and policy["source_ref"] in refs,
        "Unsubstantiated fitment policy",
    )
    instances = {i["instance_id"] for i in order["instances"] if i["function_id"] == owner}
    facts = {
        (f["subject_id"], f["property"]): f["value"]
        for f in order["facts"]
        if f["value_state"] == "KNOWN" and refs.intersection(f["assertion_ids"])
    }
    return {
        i: facts.get((i, "Fitted"))
        for i in instances
        if facts.get((i, "Signed by")) == policy["signer"]
    }


def _roots(order):
    roots = _indexed(order["root_demands"], "function_id")
    equal(sorted(roots), sorted(CATALOG), "Missing root assessment")
    bases = _indexed(order.get("demand_evidence", []), "function_id")
    require(bases.keys() <= roots.keys(), "Unknown demand owner")
    positive = {
        c["clause_id"]
        for c in order["clauses"]
        if c["statement_scope"] == "CURRENT_ORDER" and c["requirement_id"]
    }
    for owner, root in roots.items():
        state = root["demand_state"]
        basis = bases.get(owner, {})
        declared = positive.intersection(basis.get("evidence_ids", []))
        fitted = _signed_fitment(order, owner, basis) if basis.get("policy_id") else {}
        required = bool(declared) or any(v is True for v in fitted.values())
        questions = []
        resolution = "NEEDS_EVIDENCE"
        if state == "NOT_REQUIRED":
            instances = {i["instance_id"] for i in order["instances"] if i["function_id"] == owner}
            require(
                instances and not required and all(fitted.get(i) is False for i in instances),
                "Exclusion without signed negative coverage",
            )
            resolution = "EXCLUDED"
        elif state == "REQUIRED":
            require(required, "Required root without current demand")
        else:
            equal(state, "UNDETERMINED", "Unknown root state")
            if root["resolution"] == "CONFLICT":
                resolution = "CONFLICT"
                questions = [
                    f"Is {owner} required? Resolve conflicting current applicability evidence."
                ]
            else:
                require(not required, "Lost explicit demand")
                questions = [f"Confirm whether {owner} is required for this order."]
        equal(
            root,
            dict(
                function_id=owner,
                demand_state=state,
                resolution=resolution,
                unresolved_questions=questions,
                candidate_revision_ids=[],
                preferred_config_revision_id=None,
            ),
            f"Contradictory root for {owner}",
        )
    return roots


def _packet_rule(rule, document):
    # Packet rules carry the original locator and serialize the two expressions.
    # Compare those as data without evaluating the condition or its action.
    fields = {
        name: value
        for name, value in rule.items()
        if value is not None
        and name not in {"schema_version", "source_block_id", "locator", "condition", "action"}
    }
    return dict(
        fields,
        source_document=document,
        source_locator=rule["locator"],
        evidence_ids=[rule["source_block_id"]],
        predicate=rule["condition"],
        effect=rule["action"],
    )


def _dependency_targets(receipt):
    """A potential edge exists independently of the final choice or fixed pool."""
    source = receipt["source"]
    prep = source["preparation"]
    library = source["knowledge"]["contents"]
    owners = {r: f for f, family in CATALOG.items() for r in family}
    definitions = _indexed(source["knowledge"]["config_revisions"], "config_revision_id")
    equal({r: c["function_id"] for r, c in definitions.items()}, owners, "Wrong released owners")
    targets = {r: set() for r in owners}
    guards = []
    related = {f: [] for f in CATALOG}
    for rule in library["rules"]["rules"]:
        action = rule["action"]
        if action["type"] == "INFORMATIONAL":
            continue
        require(action["type"] == "REQUIRE_DEPENDENCY", "Unknown Mica rule action")
        parent, child = action["parent"], action["function_id"]
        revision = parent["config_revision_id"]
        require(
            owners.get(revision) == parent["function_id"] and child in CATALOG,
            "Unknown dependency endpoint",
        )
        targets[revision].add(child)
        guards.append(
            dict(
                **parent,
                rule_revision_id=rule["rule_revision_id"],
                predicate=encode(rule["condition"]).decode(),
            )
        )
        for f in {parent["function_id"], child}:
            related[f].append(_packet_rule(rule, library["rules"]["source"]))

    # An unreviewed submission or duplicate selection blocks the rule context.
    # A historical parent alone does not suppress possible future branches.
    for table in source["order"]["context"].get("selection_sources", []):
        rows = table["rows"]
        if table["scope"] == "SUBMITTED" or len({r["function_id"] for r in rows}) != len(rows):
            guards = []
    equal(prep["guards"], guards, "Changed potential dependency guards")

    templates = {f: [] for f in CATALOG}
    for template in library.get("compositions", []):
        group = set(template["participants"])
        require(group <= CATALOG.keys(), "Unknown template participant")
        for owner in group:
            templates[owner].append(template)
            for revision in CATALOG[owner]:
                targets[revision].update(group - {owner})
    for owner, packet in prep["packets"].items():
        require(owner in CATALOG, "Unknown prepared family")
        for field in ("rules", "composition_templates"):
            equal(
                packet.get(field, []),
                packet["candidates"].get(field, []),
                "Changed packet obligations",
            )
        equal(packet.get("composition_templates", []), templates[owner], "Different template set")
        actual = []
        for item in packet.get("rules", []):
            decoded = dict(item)
            for field in ("predicate", "effect"):
                require(isinstance(item.get(field), str), "Invalid rule expression")
                decoded[field] = read_json(item[field].encode())
            actual.append(decoded)
        equal(actual, related[owner], "Different packet rules")
    return targets


def _prepared_families(receipt):
    targets = _dependency_targets(receipt)
    trace = receipt["trace"]
    packets = receipt["source"]["preparation"]["packets"]
    # A tentative hit can expose another family without establishing demand for
    # its own owner. Once reached, inspect all retained alternatives, even when
    # the replay pool later withholds some or all of them from assessment.
    pending = set(trace["confirmed_function_ids"])
    for f in trace["tentative_function_ids"]:
        for revision in set(CATALOG[f]).intersection(trace["expanded_revision_ids"]):
            pending.update(targets[revision])
    reached = set()
    while pending:
        owner = pending.pop()
        require(owner in packets, f"Missing reachable assessment packet for {owner}")
        reached.add(owner)
        for candidate in packets[owner]["candidates"]["candidates"]:
            pending.update(targets[candidate["config_revision_id"]] - reached)
    equal(sorted(packets), sorted(reached), "Unreachable assessment packet")


def _active_rules(source, required):
    """A prepared parent creates no demand until its revision and fact both match."""
    order, plan = source["order"], source["plan"]
    choices = plan["selections"]
    edges, derived = [], []
    for rule in source["knowledge"]["contents"]["rules"]["rules"]:
        action = rule["action"]
        if action["type"] != "REQUIRE_DEPENDENCY":
            continue
        parent, target = action["parent"], action["function_id"]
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
        scope, ref = rule["scope"], rule["rule_revision_id"]
        assertion_ids = sorted(fact["assertion_ids"])
        proof = sorted(
            [
                *assertion_ids,
                rule["source_block_id"],
                _identifier("RULE-FACT", scope, fact["fact_id"]),
            ]
        )
        edges.append(
            dict(
                origin="RULE",
                source_function_id=owner,
                target_function_id=target,
                rule_revision_id=ref,
                evidence_ids=proof,
            )
        )
        snapshot = order["order_snapshot_id"]
        derived.append(
            dict(
                order_snapshot_id=snapshot,
                requirement_id=key([snapshot, ref, scope, proof]),
                scope=scope,
                source_assertion_ids=assertion_ids,
                condition=encode(condition).decode(),
                action=encode(action).decode(),
                timing=None,
                extraction_status="CONFIRMED",
            )
        )
        require(
            target not in choices or choices[target] in action["allowed_configs"],
            "Dependency contradicts selected child",
        )
    actual = [e for e in plan["dependency_edges"] if e["origin"] != "COMPOSITION"]
    equal(actual, edges, "Unsubstantiated rule dependency")
    equal(plan["active_derived_requirements"], derived, "Unsubstantiated derived demand")
    return {e["target_function_id"] for e in edges}


def _connections(source):
    plan = source["plan"]
    active = {a["template_revision_id"] for a in source["preparation"]["allocations"]}
    expected = [
        dict(
            origin="COMPOSITION",
            source_function_id=d["when_participating"],
            target_function_id=d["requires"],
            rule_revision_id=t["template_revision_id"],
            evidence_ids=[t["template_revision_id"]],
        )
        for t in source["knowledge"]["contents"]["compositions"]
        if t["template_revision_id"] in active
        for d in t["dependencies"]
        if d["when_participating"] in plan["selections"]
    ]
    actual = [e for e in plan["dependency_edges"] if e["origin"] == "COMPOSITION"]
    equal(
        sorted(actual, key=encode), sorted(expected, key=encode), "Unbound composition connection"
    )


def _search_bounds(source, checks):
    """Bound the tree without assuming an order of branching or evaluating any choice."""
    plan = source["plan"]
    search = plan["search"]
    nodes, best = search["nodes_visited"], plan["best_plan_count"]
    families = {
        f: {r for r in revs if r in checks and checks[r]["eligible"]} for f, revs in CATALOG.items()
    }
    # A branch chooses at most one revision of each function. Widest
    # families first maximize the number of prefixes, even with no pruning.
    prefixes = width = 1
    for size in sorted((len(v) for v in families.values() if v), reverse=True):
        width *= size
        prefixes += width
    require(
        type(nodes) is int and 0 <= nodes <= min(prefixes, plan["budget"]["max_nodes"]),
        "Impossible number of visited prefixes",
    )
    require(type(search["budget_exhausted"]) is bool, "Invalid budget status")
    exhausted = search["budget_exhausted"]
    equal(
        any(
            i["code"] == "SEARCH_LIMIT_REACHED" and i["resolution_target"] == "selection"
            for i in plan["issues"]
        ),
        exhausted,
        "Missing or spurious search limit",
    )
    equal(
        search["complete"],
        source["preparation"]["completeness"]["complete"] and nodes > 0 and not exhausted,
        "Inconsistent search completion",
    )
    # Every reported optimum and every rejected prefix is a distinct leaf.
    rejected = set()
    for branch in plan["rejected_branches"]:
        choices = _indexed(branch["choices"], "function_id")
        leaf = tuple(sorted((f, c["config_revision_id"]) for f, c in choices.items()))
        require(all(r in families.get(f, ()) for f, r in leaf), "Unassessed rejection")
        require(leaf not in rejected and branch["reasons"], "Unaccounted rejected branch")
        rejected.add(leaf)
    leaves = best + len(rejected)
    require(leaves <= width and leaves + (leaves > 1) <= nodes, "Impossible number of leaves")
    if best:
        require(
            all(
                families[a["function_id"]]
                for a in plan["assessments"]
                if a["demand_state"] == "REQUIRED"
            ),
            "Optimum despite an empty required family",
        )
    if search["complete"]:
        require(leaves, "Finished search without a disposition")
        equal(
            best > 1,
            any(a["resolution"] == "AMBIGUOUS_CHOICE" for a in plan["assessments"]),
            "Ambiguity and optimum count disagree",
        )


def _open_required(owner, source, candidates, checks):
    plan = source["plan"]
    complete = plan["search"]["complete"]
    if any(
        i["code"] == "AMBIGUOUS_CHOICE" and i["resolution_target"] == owner for i in plan["issues"]
    ):
        require(
            complete
            and plan["best_plan_count"] > 1
            and sum(checks[r]["eligible"] for r in candidates) > 1,
            "Unwitnessed ambiguity",
        )
        equal(
            [
                i["evidence_ids"]
                for i in plan["issues"]
                if i["code"] == "AMBIGUOUS_CHOICE" and i["resolution_target"] == owner
            ],
            [candidates],
            "Unbound alternative evidence",
        )
        return "AMBIGUOUS_CHOICE", [
            f"Which globally feasible alternative should be used for {owner}?"
        ]
    packet = source["preparation"]["packets"].get(owner)
    disputed = packet and any(i["code"] == "SOURCE_CONFLICT" for i in packet["context"]["issues"])
    disqualified = candidates and all(
        any(c["proven_failure"] for c in checks[r]["checks"]) for r in candidates
    )
    incompatibility = {
        "DEPENDENCY_CONFLICT",
        "RESOURCE_CONFLICT",
        "UNWANTED_SHARED_OUTPUT",
        "COMPOSITION_FAILED",
    }.intersection(i["code"] for i in plan["issues"])
    conflict = complete and (disputed or disqualified or incompatibility)
    state = "CONFLICT" if conflict else "NEEDS_EVIDENCE"
    return state, [f"Resolve the uncovered demand for {owner}."]


def verify_decision_inventory(receipt):
    """Reconcile both copies after the packet checks have verified each candidate proof."""
    source = receipt["source"]
    _initial_revision(source)
    _registered_context(receipt)
    order, plan = source["order"], source["plan"]
    for inventory in (
        order["context"]["catalog_function_ids"],
        source["knowledge"]["function_ids"],
        receipt["trace"]["inventory_function_ids"],
    ):
        equal(inventory, sorted(CATALOG), "Different function catalog")
    roots = _roots(order)
    _prepared_families(receipt)
    _connections(source)
    selected = plan["selections"]
    required = {f for f, r in roots.items() if r["demand_state"] == "REQUIRED"}
    required.update(a["function_id"] for a in source["preparation"]["allocations"])
    required.update(_active_rules(source, required))
    require(selected.keys() <= required <= roots.keys(), "Selection without active demand")

    # Include every assessed revision, including later exclusions, but never
    # restore a family member omitted from the fixed replay pool.
    checks = receipt["observed"]["checks"]
    equal(sorted(checks), receipt["observed"]["checked"], "Inconsistent checked inventory")
    _search_bounds(source, checks)
    expected = []
    unresolved = []
    for owner in sorted(roots):
        root = roots[owner]
        state = "REQUIRED" if owner in required else root["demand_state"]
        candidates = sorted(set(CATALOG[owner]).intersection(checks))
        revision = selected.get(owner)
        if owner in selected:
            require(
                revision in candidates and root["demand_state"] != "NOT_REQUIRED",
                "Selection outside assessed demand",
            )
            resolution, questions = "PROPOSED", []
        elif state == "REQUIRED":
            unresolved.append(owner)
            resolution, questions = _open_required(owner, source, candidates, checks)
        else:
            if state == "UNDETERMINED":
                unresolved.append(owner)
            resolution, questions = root["resolution"], root["unresolved_questions"]
        expected.append(
            dict(
                function_id=owner,
                demand_state=state,
                resolution=resolution,
                unresolved_questions=questions,
                candidate_revision_ids=candidates,
                preferred_config_revision_id=revision,
            )
        )
    for record in (plan, source["decision"]["payload"]):
        equal(record["assessments"], expected, "Decision inventory contradicts assessed demand")
    equal(plan["search"]["unresolved_function_ids"], unresolved, "Unresolved inventory drift")

"""Audit returned domain records as JSON. No matcher or selection code is imported."""

import re
from collections import Counter, defaultdict
from uuid import NAMESPACE_URL, uuid5

from evals.runners import local_evidence, measurement, native_evidence
from evals.runners.candidate_evidence import direction as _direction
from evals.runners.composition_evidence import representatives as _identity
from evals.runners.decision_inventory import verify_decision_inventory
from evals.runners.disposition import blocker, verify_validation_issues
from evals.runners.records import (
    _check_digest,
    _identifier,
    _indexed,
    equal,
    key,
    require,
    retained_candidates,
)
from evals.runners.references import CATALOG, encode
from evals.runners.row_evidence import (
    check_search,
    exploration_text,
    exploratory_terms,
    identity_sources,
    matched_prefix,
    vocabulary,
    witnesses,
)

REQUIRED = "REQUIRED_CONDITION"
VERIFIERS = {"EXACT_FIELD", "APPROVED_RULE", "TRUTH_TABLE", "EVENT_TRACE", "MANUAL_REVIEW"}


def checksum(value):
    return isinstance(value, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", value)


def _required(c):
    return c.get("decision_role", REQUIRED) == REQUIRED


def _method(c):
    return c.get("method") or c["comparator"]


def _independent(c):
    return _method(c) in VERIFIERS and bool(c["evidence_ids"])


def _passed(c):
    return _independent(c) and (
        (c["outcome"] == "PASS" and c["applicable"] is not False)
        or (c["outcome"] == "NOT_APPLICABLE" and c["applicable"] is False)
    )


def _describe(c):
    return dict(
        id=c["check_id"],
        method=_method(c),
        role=c.get("decision_role", REQUIRED),
        result=c["outcome"],
        applicable=c["applicable"],
        proven_failure=_required(c)
        and _independent(c)
        and c["outcome"] == "FAIL"
        and c["applicable"] is not False,
        field=c["operands"]["target"] if c.get("operands") else c.get("reason"),
        proof=key(c),
    )


def _candidate(record):
    needed = [c for c in record["checks"] if _required(c)]
    eligible = (
        record["evidence_sufficient"]
        and any(c["outcome"] == "PASS" for c in needed)
        and all(_passed(c) for c in needed)
        and not any(i["severity"] == "BLOCKING" for i in record["issues"])
    )
    return dict(
        context=record["context_hash"],
        eligible=eligible,
        issues=sorted({i["code"] for i in record["issues"]}),
        checks=[_describe(c) for c in record["checks"]],
    )


def _decision_evidence(order, plan):
    # Claims can share sources with the underlying order. Rebuild the union,
    # including the still-live sources when the audit removes every claim.
    ids = {a["assertion_id"] for a in order["assertions"]}
    ids.update(b["block_id"] for b in order["source_blocks"])
    ids.update(
        r["requirement_id"] for r in order["requirements"] + plan["active_derived_requirements"]
    )
    ids.update(link["link_id"] for link in order["links"])
    ids.update(d["document"]["document_id"] for d in order["context"].get("selection_sources", []))
    for record in order.get("demand_evidence", []) + plan["dependency_edges"]:
        ids.update(record["evidence_ids"])
    for claim in plan["coverage_claims"]:
        ids.update(claim["result"]["evidence_ids"])
    return sorted(ids)


def _report_binding(report, payload):
    payload_hash = key(payload)
    revision = str(uuid5(NAMESPACE_URL, payload_hash))
    equal(report["payload_hash"], payload_hash, "Wrong validation payload")
    equal(report["decision_revision_id"], revision, "Wrong validation revision")
    checks = _indexed(report["checks"], "check_id")
    issues = _indexed(report["issues"], "issue_id")
    equal(
        report["report_id"],
        _identifier("REPORT", revision, payload_hash, report["validator_version"], checks, issues),
        "Wrong report identity",
    )
    _check_digest(report, "report_hash")


def _search(plan, report, receipt):
    search = plan["search"]
    count = plan["best_plan_count"]
    complete = search["complete"]
    require(type(complete) is bool, "Invalid completeness")
    require(type(count) is int and 0 <= count <= search["nodes_visited"], "Invalid optimum count")
    require(not plan["selections"] or count, "Selections without a witness")
    require(
        not complete
        or (
            receipt["preparation_complete"]
            and not search["budget_exhausted"]
            and search["nodes_visited"] > 0
        ),
        "Unfinished search",
    )
    equal(plan["preference_optimal"], complete and count > 0, "Unproven optimum")
    unresolved = sorted(
        a["function_id"]
        for a in plan["assessments"]
        if a["resolution"] not in {"PROPOSED", "EXCLUDED"}
    )
    equal(search["unresolved_function_ids"], unresolved, "Changed unresolved search inventory")
    equal(
        search["searched_revision_ids"], receipt["observed"]["checked"], "Changed search inventory"
    )
    unique = complete and count == 1 and search["nodes_visited"] > len(plan["selections"])
    equal(
        any(i["code"] == "INCOMPLETE_SELECTION" for i in report["issues"]),
        not unique,
        "Search and validation disagree",
    )
    equal(
        report["approval_eligible"],
        not any(i["severity"] == "BLOCKING" for i in report["issues"])
        and all(_passed(c) for c in report["checks"] if _required(c)),
        "Approval does not match independent findings",
    )
    if report["approval_eligible"]:
        require(
            unique
            and not any(i["severity"] == "BLOCKING" for i in plan["issues"] + report["issues"]),
            "Approval without unique unblocked selection",
        )


def _needs_revised_scope(order):
    """Identify the retained v1 markers even on a receipt predating their interpretation."""
    if native_evidence.unassigned_rows(order):
        return True
    review = order["context"].get("review") or {}
    for fact in review.get("facts", []):
        if native_evidence.reserved(fact["value"]):
            return True
    pending = {}
    for clause in order["clauses"]:
        if clause["statement_scope"] == "CURRENT_ORDER":
            text = clause["raw_text"]
            if native_evidence.reserved(
                text.rpartition("=")[-1]
            ) or native_evidence.reserved_literal(text):
                return True
            if text.startswith(("WHEN ", "当 ")) and native_evidence.reserved(
                re.split(r"[\s(),=]+", text)
            ):
                return True
        if clause.get("disposition") == "UNRESOLVED":
            ref = clause["source_span"]
            ident = ref["block_id"]
            finish = ref["text_span"]["end"]
            pending[ident] = min(pending.get(ident, finish), finish)
    v1 = {
        d["document_id"]
        for d in order["source_documents"]
        if d.get("layout_profile") == "mica-logic-v1"
    }
    for block in order["source_blocks"]:
        columns = block.get("formatting", {})
        if (
            block["document_id"] not in v1
            or block["effective_status"] != "CURRENT"
            or columns.get("header") != "Control description"
            or columns.get("statement_scope") != "CURRENT_ORDER"
        ):
            continue
        lines = [line for line in block["raw_text"].splitlines() if line.strip()]
        if len(lines) >= 2 and (
            pending.get(block["block_id"], len(block["raw_text"])) < len(block["raw_text"].rstrip())
            or any(line != line.lstrip() for line in lines[1:])
        ):
            return True
    return False


def _negative_scope(order):
    if any(
        c.get("statement_scope") == "CURRENT_ORDER"
        and c.get("kind") == "DEMAND"
        and c.get("disposition") == "PARSED"
        and not c.get("requirement_id")
        for c in order["clauses"]
    ):
        return True
    # Reconstruct the original schedule by column. A derived property with the
    # same name as a header is anchored to prose, not to that column.
    current = [
        a
        for a in order["assertions"]
        if a.get("statement_scope") == "CURRENT_ORDER" and a.get("review_state") != "REJECTED"
    ]
    if not any(a["property"] == "Fitted" and a["value"] is False for a in current):
        return False
    profiles = {d["document_id"]: d["layout_profile"] for d in order["source_documents"]}
    blocks = {
        b["block_id"]: b for b in order["source_blocks"] if b["effective_status"] == "CURRENT"
    }
    labels, negative = {}, set()
    for a in current:
        field = a["property"]
        block = blocks.get(a["source_block_ids"][0])
        if not block or block["formatting"].get("header") != field:
            continue
        if field == "Fitted" and a["value"] is False:
            negative.add(a["subject_id"])
        if field in {"Item", "Device", "Component"} and isinstance(a["value"], str):
            labels[a["subject_id"]] = (profiles[block["document_id"]], a["value"])
    if not negative:
        return False
    registry = order.get("registry")
    if not registry or order["context"]["language_profile"] != "mica-v1":
        return True
    aliases = {
        (a["layout_profile"], a["label"]): a["function_id"]
        for a in registry["aliases"]
        if a.get("location") is None
    }
    occurrences = Counter(aliases.get(field, field[1]) for field in labels.values())
    excluded = {labels.get(row) for row in negative}
    return any(
        (p["layout_profile"], p["subject"]) in excluded and occurrences[p["function_id"]] > 1
        for p in registry["completeness_policies"]
    )


def validator_version(order, components):
    """Rebuild the recorded report version from native facts, independently of the worker."""
    context = order["context"]
    actions = [r["behavior"] for r in order["requirements"] if r.get("behavior") is not None]
    repeated_resets = sum(a.get("reset") is not None for a in actions) > 1
    revised_sources = context["language_profile"] == "mica-v1" and (
        any(d.get("layout_profile") == f"mica-{d['role']}-v2" for d in order["source_documents"])
        or any(
            a["property"]
            in {
                "connection_mode",
                "communication_id",
                "network",
                "signal",
                "decoding",
                "frame_format",
                "controller",
                "connector",
                "pin",
                "hardware_revision",
                "port_role",
                "direction",
                "bindings",
            }
            or (
                a["property"] in {"call_interface", "input"}
                and (a.get("raw_text") or "").startswith(("SET ", "设置 "))
            )
            for a in order["assertions"]
        )
        or any(c.get("kind") == "DEMAND" and c.get("function_id") for c in order["clauses"])
        or native_evidence.competing_values(order["assertions"])
        or _needs_revised_scope(order)
    )
    repeated_output = len({a["output"] for a in actions}) != len(actions)
    linked = repeated_output or repeated_resets or revised_sources or _negative_scope(order)
    equal("link_policy" in context, linked, "Unexpected link policy field")
    equal(
        context.get("link_policy"),
        components["link_policy"] if linked else None,
        "Wrong link policy",
    )
    policies = []
    if len(actions) > 1:
        policies.append(components["source_actions"])
    if linked:
        policies.append(components["link_policy"])
    domain = context.get("behavior_domain")
    if actions and domain and domain.get("evidence_ids"):
        policies.append(components["domain_evidence"])
    base = components["validator"]
    if not policies:
        return base
    checks = [components[name] for name in ("candidate", "behavior", "composition")]
    return base + "/" + key(checks + policies)


def _selection(receipt):
    source = receipt["source"]
    order, plan, prep, decision, report = (
        source[k] for k in ("order", "plan", "preparation", "decision", "report")
    )
    payload = decision["payload"]
    equal(key(order), receipt["order_hash"], "Inconsistent order")
    equal(key(plan), receipt["plan_hash"], "Inconsistent plan")
    equal(key(source["knowledge"]), receipt["knowledge_hash"], "Inconsistent library")
    equal(key(payload), receipt["decision_hash"], "Wrong decision digest")
    equal(payload["evidence_ids"], _decision_evidence(order, plan), "Different decision sources")
    _report_binding(report, payload)
    _check_digest(prep, "preparation_hash")
    for k in ("order_content_hash", "knowledge_hash", "preparation_hash"):
        equal(plan[k], prep[k], "Plan preparation disagreement")
    equal(plan["preparation_hash"], receipt["preparation_hash"], "Wrong preparation")
    equal(plan["order_content_hash"], receipt["order_hash"], "Changed order")
    equal(plan["knowledge_hash"], receipt["knowledge_hash"], "Changed knowledge")
    equal(prep["discovery_hash"], receipt["trace_hash"], "Changed discovery")
    equal(plan["discovery_policy"], receipt["trace"]["policy"], "Policy switch")
    equal(plan["row_limit"], receipt["limit"], "Changed cutoff")
    equal(plan["preparation_limit"], receipt["preparation_limit"], "Changed limit")
    equal(plan["budget"], receipt["budget"], "Changed search budget")
    for obj in (plan, prep):
        equal(obj.get("candidate_pool"), receipt["pool"], "Different fixed pool")
    equal(report["report_hash"], receipt["report_hash"], "Wrong report digest")
    equal(report["payload_hash"], receipt["decision_hash"], "Wrong report target")
    equal(report["decision_revision_id"], decision["decision_revision_id"], "Wrong decision")
    equal(decision["payload_hash"], receipt["decision_hash"], "Wrong decision binding")
    equal(
        report["validator_version"],
        validator_version(order, receipt["components"]),
        "Validator drift",
    )
    equal(payload["order_snapshot_id"], order["order_snapshot_id"], "Decision on wrong order")
    equal(
        payload["knowledge_snapshot_id"], source["knowledge"]["snapshot_id"], "Decision knowledge"
    )
    equal(payload["order_snapshot_id"], receipt["order_snapshot_id"], "Order identity")
    equal(payload["knowledge_snapshot_id"], receipt["knowledge_id"], "Knowledge identity")
    equal(payload["selections"], plan["selections"], "Selection disagreement")
    for k, field in (("issues", "issue_id"), ("assessments", "function_id"), ("facts", "fact_id")):
        expected = order[k] if k == "facts" else plan[k]
        equal(_indexed(payload[k], field), _indexed(expected, field), "Decision content")
    obs = receipt["observed"]
    equal(obs["decisions"], sorted(plan["selections"].items()), "Decision rows")
    equal(
        obs["assessments"],
        {a["function_id"]: [a["demand_state"], a["resolution"]] for a in plan["assessments"]},
        "Assessment disagreement",
    )
    equal(
        receipt["preparation_complete"],
        prep["completeness"]["complete"],
        "Preparation completeness",
    )
    equal(obs["complete"], plan["search"]["complete"], "Search completeness")
    equal(obs["approval_eligible"], report["approval_eligible"], "Eligibility drift")
    equal(receipt["usage"]["nodes"], plan["search"]["nodes_visited"], "Nodes")
    equal(receipt["usage"]["search_exhausted"], plan["search"]["budget_exhausted"], "Budget used")
    _search(plan, report, receipt)
    for name, kind in (("connections", "COMPOSITION"), ("dependencies", "RULE")):
        edges = sorted(
            [e["source_function_id"], e["target_function_id"], e["rule_revision_id"]]
            for e in plan["dependency_edges"]
            if e["origin"] == kind
        )
        equal(obs[name], edges, "Changed active relationships")
    equal(
        receipt["obligations"],
        dict(
            requirements=key(order["requirements"]),
            root=key(order["root_demands"]),
            residual=key(order.get("residual_demands", [])),
            clauses=key(order["clauses"]),
            allocations=key(prep["allocations"]),
            guards=key(prep["guards"]),
        ),
        "Wrong obligation hashes",
    )


def _packet(owner, packet, prep):
    context = packet["context"]
    candidates = packet["candidates"]
    context_hash = key(context)
    _check_digest(context, "projection_hash")
    equal(context["function_id"], owner, "Wrong packet owner")
    equal(context["order_content_hash"], prep["order_content_hash"], "Different packet order")
    equal(candidates["context_hash"], context_hash, "Wrong assessment context")
    require(context_hash in prep["assessments"], "Missing assessment context")
    group = prep["assessments"][context_hash]
    retained = retained_candidates(packet)
    excluded = _indexed(
        [x["candidate"] for x in candidates.get("exclusions", [])], "config_revision_id"
    )
    family = candidates["search"]["searched_revision_ids"]
    equal(sorted([*retained, *excluded]), family, "Missing or repeated retrieved revision")
    actual = [c["config_revision_id"] for c in group]
    expected = (
        family
        if "candidate_pool" not in prep
        else sorted(set(family) & set(prep["candidate_pool"]))
    )
    equal(actual, expected, "Incomplete assessment family")
    equal(
        packet["assessments"],
        [c for c in group if c["config_revision_id"] in retained],
        "Different packet assessments",
    )
    return context_hash


def _claim(request, revision, method, version, scope, evidence, applicable):
    return dict(
        requirement_id=request["requirement_id"],
        config_revision_id=revision,
        covered_behavior=request["action"],
        verification_method=method,
        result=dict(
            schema_version="1.0",
            outcome="PASS",
            verifier_version=version,
            evidence_ids=sorted(evidence),
            counterexample=None,
            verification_scope=scope,
            unknowns=[],
            applicable=applicable,
        ),
    )


def _connections(template, selected, request, catalog, version):
    # Each endpoint has its own port evidence, even when both sides agree.
    template_id = template["template_revision_id"]
    for link in template["connections"]:
        sender, receiver = selected[link["producer"]], selected[link["consumer"]]
        path = f"{link['producer']}/{link['output']}->{link['consumer']}/{link['input']}"
        for rev, name, direction in (
            (sender, link["output"], "OUT"),
            (receiver, link["input"], "IN"),
        ):
            candidate = catalog[rev]
            ports = [
                p for p in candidate["ports"] if p["name"] == name and p["direction"] == direction
            ]
            require(len(ports) == 1, "Unbound port")
            port = ports[0]
            refs = {
                template_id,
                *request["source_assertion_ids"],
                *port["evidence_ids"],
                *candidate["formal_behavior"]["evidence_ids"],
            }
            for field in ("signal_identity", "polarity_or_encoding", "timing", "reset"):
                target = f"{path}/{field}"
                values = [port[field]]
                if direction == "OUT" and field == "timing":
                    # The second operand records the actual pulse width in the released rule.
                    drivers = [
                        r for r in candidate["formal_behavior"]["rules"] if r["output"] == name
                    ]
                    require(len(drivers) == 1, "Ambiguous pulse driver")
                    values.append(f"pulse-{drivers[0]['timeout_ms']}ms")
                require(all(v == link[field] for v in values), "Inconsistent connected port")
                yield dict(
                    check_id=_identifier("PORT", template_id, target, rev, sender, receiver),
                    config_revision_id=rev,
                    requirement_ids=[request["requirement_id"]],
                    evidence_ids=sorted(refs),
                    outcome="PASS",
                    comparator=version,
                    method="EXACT_FIELD",
                    applicable=None,
                    counterexample=None,
                    reason=field,
                    operands=dict(target=target, order_value=link[field], candidate_value=values),
                )


def _joint_coverage(receipt, catalog, requirements):
    source = receipt["source"]
    selected = source["plan"]["selections"]
    checks, claims = [], []
    # A successful local allocation is only one participant's evidence.
    # The shared requirement needs both per-port checks and the joint verdict.
    version = receipt["components"]["composition"]
    templates = _indexed(source["knowledge"]["contents"]["compositions"], "template_revision_id")
    groups = defaultdict(list)
    for item in source["preparation"]["allocations"]:
        groups[item["template_revision_id"], item["requirement_id"]].append(item)
    for (template_id, req_id), allocations in groups.items():
        template, request = templates[template_id], requirements[req_id]
        participants = set(template["participants"])
        if not participants <= selected.keys():
            continue
        equal(
            sorted((a["function_id"], a["clause_id"]) for a in allocations),
            sorted((a["function_id"], a["clause_id"]) for a in template["obligations"]),
            "Incomplete composition allocation",
        )
        refs = {template_id, *(i for a in allocations for i in a["source_assertion_ids"])}
        for owner in participants:
            candidate = catalog[selected[owner]]
            refs.update(candidate["source_block_ids"])
            refs.update(candidate.get("parent_block_ids", []))
        steps = template["trace"]
        scope = f"Connected trace in ms {[step['ms'] for step in steps[:64]]}, {len(steps)} steps"
        checks.extend(_connections(template, selected, request, catalog, version))
        for owner in participants:
            rev = selected[owner]
            claims.append(_claim(request, rev, "CONNECTED_TRACE", version, scope, refs, None))
            checks.append(
                dict(
                    check_id=_identifier("JOINT", template_id, rev, req_id),
                    config_revision_id=rev,
                    requirement_ids=[req_id],
                    method="EVENT_TRACE",
                    comparator=version,
                    outcome="PASS",
                    evidence_ids=sorted(refs),
                    applicable=True,
                    verification_scope=scope,
                    counterexample=None,
                )
            )
    return checks, claims


def _coverage(receipt, checked):
    source = receipt["source"]
    prep, plan, order, report = (source[k] for k in ("preparation", "plan", "order", "report"))
    selected = plan["selections"]
    catalog = _indexed(source["knowledge"]["config_revisions"], "config_revision_id")
    requirements = _indexed(order["requirements"], "requirement_id")
    checks, claims = _joint_coverage(receipt, catalog, requirements)
    evidence = set(requirements)
    evidence.update(d["document_id"] for d in order["source_documents"])
    for event in order.get("demand_evidence", []) + plan["dependency_edges"] + report["issues"]:
        evidence.update(event["evidence_ids"])
    for owner, revision in selected.items():
        context = prep["packets"][owner]["context"]
        evidence.update(context.get("identity_sources", []))
        evidence.update(catalog[revision]["source_block_ids"])
        evidence.update(catalog[revision].get("parent_block_ids", []))
        local = checked[revision]["checks"]
        checks.extend(local)
        for req in context["requirements"]:
            if req.get("composition"):
                continue
            equal(req, requirements.get(req["requirement_id"]), "Unbound local requirement")
            proof = [
                c
                for c in local
                if _required(c)
                and _passed(c)
                and (
                    req["requirement_id"] in c["requirement_ids"]
                    or req["action"] == f"Require {owner}"
                )
            ]
            passed = {
                c["operands"]["target"]
                for c in proof
                if c.get("operands") and c["outcome"] == "PASS"
            }
            if proof and set(req.get("property_keys", ())) <= passed:
                refs = set(req["source_assertion_ids"])
                refs.update(i for c in proof for i in c["evidence_ids"])
                claims.append(
                    _claim(
                        req,
                        revision,
                        "INDEPENDENT_LOCAL_CHECKS",
                        "selection-coverage-v1",
                        req["scope"],
                        refs,
                        True,
                    )
                )
    missing = requirements.keys() - {c["requirement_id"] for c in claims}
    uncovered = []
    for issue in report["issues"]:
        if issue["code"] != "UNCOVERED_REQUIREMENT":
            continue
        ref = issue["resolution_target"]
        if ref in CATALOG:
            continue  # The search accounts for family-level failures separately.
        require(ref in requirements, "Unknown uncovered requirement")
        equal(
            issue["evidence_ids"],
            sorted(requirements[ref]["source_assertion_ids"]),
            "Unbound source for uncovered requirement",
        )
        uncovered.append(ref)
    equal(sorted(missing), sorted(uncovered), "Missing requirement disposition")
    equal(
        sorted(plan["coverage_claims"], key=encode),
        sorted(claims, key=encode),
        "Unsupported coverage claims",
    )
    equal(
        report["checks"],
        sorted(checks, key=lambda c: c["check_id"]),
        "Incomplete independent checks",
    )
    evidence.update(i for c in checks for i in c["evidence_ids"])
    equal(report["evidence_ids"], sorted(evidence), "Changed validation evidence")


def _checks(receipt):
    source = receipt["source"]
    prep, report, plan = source["preparation"], source["report"], source["plan"]
    obs = receipt["observed"]
    checked = {}
    mandatory = [
        dict(
            config_revision_id=c["config_revision_id"],
            method=_method(c),
            outcome=c["outcome"],
            applicable=c["applicable"],
            evidence_ids=c["evidence_ids"],
        )
        for c in report["checks"]
        if _required(c)
    ]
    equal(obs["required_checks"], mandatory, "Incomplete independent validation")
    projected = {}
    families = {}
    found = defaultdict(set)
    contexts = set()
    representatives = _identity(source["order"])
    assignments = local_evidence.assignments(source)
    for owner, p in prep["packets"].items():
        contexts.add(_packet(owner, p, prep))
        measurement.packet(receipt, owner, p, assignments, representatives)
        families[owner] = sorted(p["candidates"]["search"]["searched_revision_ids"])
        for f in p["context"]["facts"]:
            found[f["fact_id"]].add(owner)
    equal(sorted(contexts), sorted(prep["assessments"]), "Unbound assessments")
    equal(
        prep["allocations"],
        [a for p in prep["packets"].values() for a in p["obligations"]],
        "Allocation disagreement",
    )
    equal(families, receipt["families"], "Family inventory drift")
    trace = receipt["trace"]
    require(set(trace["confirmed_function_ids"]) <= set(families), "Missing confirmed assessments")
    selected = set(plan["selections"].values())
    for context, group in prep["assessments"].items():
        for a in group:
            rev = a["config_revision_id"]
            require(
                rev not in projected and a["context_hash"] == context, "Ambiguous candidate record"
            )
            projected[rev] = _candidate(a)
            if rev in selected:
                require(projected[rev]["eligible"], "Unqualified selection")
                checked[rev] = a
    equal(projected, obs["checks"], "Candidate proofs disagree")
    require(selected <= projected.keys(), "Unexamined choice")
    _coverage(receipt, checked)
    targets = {i["issue_id"]: [i["code"], i["resolution_target"]] for i in report["issues"]}
    equal(receipt["targets"], targets, "Original issue targets lost")
    issues = [
        dict(code=i["code"], target=t, severity=i["severity"])
        for i in report["issues"]
        for t in sorted(found.get(i["resolution_target"], {i["resolution_target"]}))
    ]
    equal(issues, obs["issues"], "Issue mapping drift")
    packet = next(
        (
            p
            for _, p in sorted(prep["packets"].items())
            if p["assessments"] and p["context"]["requirements"]
        ),
        None,
    )
    equal(receipt["advisory_packet"], key(packet) if packet else None, "Different advice packet")


def _lineage(clauses, blocks):
    return key(
        sorted(
            (
                c["statement_scope"],
                str(blocks[c["source_span"]["block_id"]]["formatting"].get("header", "")),
                c["raw_text"].strip(),
            )
            for c in clauses
            if c["statement_scope"] == "CURRENT_ORDER"
        )
    )


def _native(receipt):
    obs = receipt["observed"]
    order = receipt["source"]["order"]
    blocks = _indexed(order["source_blocks"], "block_id")
    documents = _indexed(order["source_documents"], "document_id")
    rows = defaultdict(list)
    # Preserve row identity for clauses without a subject, including unscoped
    # residuals. Native sheets can have repeated line numbers in different files.
    native_rows = {}
    by_location = {}
    for c in order["clauses"]:
        block = blocks[c["source_span"]["block_id"]]
        loc = block["locator"]
        location = (block["document_id"], loc["sheet"], re.sub("^[A-Z]+", "", loc["cells"][0]))
        native_rows[c["clause_id"]] = location
        if c["subject_id"] is not None:
            by_location[location] = c["subject_id"]
    addresses = {}
    by_assertion = defaultdict(set)
    subjects = {}
    native = {}
    for c in order["clauses"]:
        b = blocks[c["source_span"]["block_id"]]
        doc = documents[b["document_id"]]
        equal("sha256:" + receipt["files"][doc["role"] + ".xlsx"], doc["byte_hash"], "Source drift")
        loc = b["locator"]
        addr = f"{doc['role']}/{loc['sheet']}/{loc['cells'][0]}"
        equal(obs["coverage"][addr]["id"], b["block_id"], "Wrong source")
        equal(obs["coverage"][addr]["text"], key(b["raw_text"]), "Wrong source text")
        native[addr] = c["statement_scope"]
        addresses[c["clause_id"]] = addr
        native_row = native_rows[c["clause_id"]]
        row = c["subject_id"] or by_location.get(native_row) or _identifier("QUERY", *native_row)
        rows[row].append(c)
        if loc["cells"][0].startswith("A"):
            subjects[row] = addr
        for ref in c["assertion_ids"]:
            by_assertion[ref].add(addr)
    for query in receipt["trace"]["queries"]:
        ids = sorted({c["source_span"]["block_id"] for c in query["clauses"]})
        require(ids and set(ids) <= blocks.keys(), "Unbound query clauses")
        equal(query["blocks"], [blocks[i] for i in ids], "Changed query blocks")
        equal(query["document"], documents[blocks[ids[0]]["document_id"]], "Changed query document")
    measurement.cell_ledger(order, obs, addresses, receipt["components"]["language"])
    equal(sorted(obs["coverage"]), sorted(native), "Invented cell")
    equal(obs["evidence"], native, "Invented scope")
    equal(
        obs["fact_inputs"],
        sorted(
            {k for f in order["facts"] for ref in f["assertion_ids"] for k in by_assertion[ref]}
        ),
        "Incorrect fact source",
    )
    equal(
        obs["joins"],
        sorted(
            [subjects[e["source_entity_id"]], subjects[e["target_entity_id"]]]
            for e in order["links"]
            if e["disposition"] == "ACCEPTED"
        ),
        "Unbound join",
    )
    residual = order.get("residual_demands", [])
    equal(
        obs["residuals"],
        sorted(addresses[d["clause_id"]] + "@" + d["clause_id"] for d in residual),
        "Changed residual",
    )
    representatives = _identity(order)
    lineages = {row: representatives.get(row, _lineage(v, blocks)) for row, v in rows.items()}
    receipts = defaultdict(list)
    for row, clauses in rows.items():
        for c in sorted(clauses, key=lambda c: c["source_span"]["text_span"]["start"]):
            receipts[addresses[c["clause_id"]]].append(
                key([lineages[row], c["statement_scope"], c["raw_text"]])
            )
    equal({k: key(v) for k, v in receipts.items()}, obs["lineages"], "Lineage drift")
    return rows, representatives, lineages


def _passes(query, trace):
    hits = [h["config_revision_id"] for h in query["hits"]]
    equal(query["disposition"], "HITS" if hits else "ZERO_HITS", "Wrong row disposition")
    search = query["search"]
    require(isinstance(search, dict) and isinstance(search.get("passes"), list), "Missing search")
    broad = trace["policy"] == "hybrid" and len(search["passes"]) == 2
    visited = check_search(search, trace["row_limit"], broad)
    matched = query["matched_revision_count"]
    require(type(matched) is int and matched >= 0, "Invalid row hit count")
    first = search["passes"][0]
    if broad:
        equal(
            search["passes"][1]["eligible_count"],
            sum(map(len, CATALOG.values())),
            "Wrong inventory",
        )
        require(first["eligible_count"] <= matched <= len(visited), "Wrong count")
        equal(first["revision_ids"], visited[: len(first["revision_ids"])], "Missing first pass")
    else:
        equal(matched, first["eligible_count"], "Wrong count")
    equal(hits, visited[:matched], "Incorrect hit order")


def _queries(receipt, rows, representatives, functions, uncertain):
    order, trace = receipt["source"]["order"], receipt["trace"]
    residuals = {d["clause_id"] for d in order.get("residual_demands", [])}
    equal(trace["residual_clause_ids"], sorted(residuals), "Lost discovery residual")
    competing = defaultdict(list)
    for link in order["links"]:
        if link["disposition"] == "UNCERTAIN":
            for endpoint in ("source_entity_id", "target_entity_id"):
                competing[link[endpoint]].append(link["link_id"])
    expected = {}
    by_row = {}
    substantive = []
    for row, clauses in rows.items():
        current = [c for c in clauses if c["statement_scope"] == "CURRENT_ORDER"]
        entity = representatives.get(row, row)
        by_row[row] = {c["function_id"] or functions.get(entity) for c in current} - {None}
        if not any(
            c["raw_text"].strip() and c["disposition"] != "IRRELEVANT" for c in current
        ) and not any(
            c["statement_scope"] is None and c["clause_id"] in residuals for c in clauses
        ):
            continue
        substantive.append(row)
        owners = by_row[row] & CATALOG.keys() if len(by_row[row]) == 1 else set()
        residual = any(c["clause_id"] in residuals for c in clauses)
        if trace["policy"] == "function":
            continue
        if trace["policy"] == "row":
            trigger = "CURRENT_ROW"
        elif residual:
            trigger = "RESIDUAL_DEMAND"
        elif competing[row]:
            trigger = "COMPETING_LINK"
        elif not owners:
            trigger = "UNRESOLVED_MAPPING"
        else:
            continue
        exact = (
            next(iter(owners))
            if len(owners) == 1 and not competing[row] and entity not in uncertain
            else None
        )
        expected[row] = (trigger, exact, sorted(competing[row]), residual)
    equal(receipt["observed"]["query_rows"], sorted(substantive), "Incomplete source row inventory")
    equal(
        [q["row_id"] for q in trace["queries"]], sorted(expected), "Wrong discovery row inventory"
    )
    return expected, by_row


def _trace(receipt, rows, representatives, lineages):
    order = receipt["source"]["order"]
    trace = receipt["trace"]
    equal(trace["row_limit"], receipt["limit"], "Changed discovery cutoff")
    library = receipt["source"]["knowledge"]
    revisions = _indexed(library["config_revisions"], "config_revision_id")
    definitions = _indexed(library["contents"]["attributes"]["definitions"], "attribute_code")
    assertions = _indexed(order["assertions"], "assertion_id")
    functions = {i["instance_id"]: i["function_id"] for i in order["instances"]}
    uncertain = {i["resolution_target"] for i in order["issues"] if i["code"] == "AMBIGUOUS_JOIN"}
    for i in order["issues"]:
        if i["code"] == "LINK_SCOPE_LIMIT":
            uncertain.update(
                representatives.get(k, k)
                for k, v in rows.items()
                if any(c["source_span"]["block_id"] in i["evidence_ids"] for c in v)
            )
    conflicts = {
        (f["subject_id"], f["property"]) for f in order["facts"] if f["value_state"] == "CONFLICT"
    }
    queries, owners = _queries(receipt, rows, representatives, functions, uncertain)
    sources = identity_sources(order, rows, representatives, functions, assertions)
    native_evidence.verify(receipt, rows, representatives, lineages, owners, sources, uncertain)
    required = {d["function_id"] for d in order["root_demands"] if d["demand_state"] == "REQUIRED"}
    excluded = {
        d["function_id"] for d in order["root_demands"] if d["demand_state"] == "NOT_REQUIRED"
    }
    scoped = {f for group in owners.values() if len(group) == 1 for f in group}
    if "link_policy" in order["context"]:
        # The observed device remains a comparison target even when
        # a different FUNCTION is claimed on the same native row.
        for row, group in owners.items():
            owner = functions.get(representatives.get(row, row))
            if owner in group:
                scoped.add(owner)
    confirmed = ((required | scoped) - excluded) & CATALOG.keys()
    equal(trace["confirmed_function_ids"], sorted(confirmed), "Unsubstantiated discovery owners")
    unknown = {
        d["function_id"]
        for d in order.get("residual_demands", [])
        if d["function_id"] and d["function_id"] not in CATALOG and trace["policy"] != "row"
    }
    searches = trace.get("explorations", {})
    require(isinstance(searches, dict), "Missing exploration records")
    equal(sorted(searches), sorted(unknown), "Wrong named explorations")
    words = {}
    exploratory = set()
    if unknown:
        words = {wide: vocabulary(library, wide) for wide in (False, True)}
    for owner, search in searches.items():
        check_search(search, 20, True, owner)
        text = exploration_text(owner, order, rows, owners, representatives, functions, uncertain)
        exploratory.update(
            matched_prefix(
                search,
                revisions,
                exploratory_terms(text, words[False], False),
                exploratory_terms(text, words[True], True),
            )
        )
    contributions_by_revision = defaultdict(set)
    for q in trace["queries"]:
        _passes(q, trace)
        row = q["row_id"]
        expected = sorted(
            rows[row],
            key=lambda c: (c["source_span"]["block_id"], c["source_span"]["text_span"]["start"]),
        )
        equal(q["clauses"], expected, "Missing or altered clause")
        entity = representatives.get(row, row)
        current = [c for c in expected if c["statement_scope"] == "CURRENT_ORDER"]
        trigger, exact, competing, residual = queries[row]
        equal(q.get("identity_sources", []), sorted(sources[entity]), "Wrong identity sources")
        equal(q["trigger"], trigger, "Wrong query trigger")
        equal(
            q["instance_id"], entity if rows[row][0]["subject_id"] else None, "Wrong query instance"
        )
        equal(q["competing_link_ids"], competing, "Wrong competing links")
        equal(q.get("resolved_owner"), None if residual else exact, "Wrong resolved owner")
        broad = trace["policy"] == "hybrid" and not exact
        passes = q["search"]["passes"]
        equal(len(passes), 2 if broad else 1, "Wrong search width")
        tokens = {}
        for stage in passes:
            wide = stage["method"] == "BROAD"
            if wide not in words:
                words[wide] = vocabulary(library, wide)
            matches = witnesses(
                current, lineages[row], exact, functions.get(entity), revisions, words[wide], wide
            )
            tokens[wide] = {r: {m["token"] for m in evidence} for r, evidence in matches.items()}
        prefix = matched_prefix(q["search"], revisions, tokens[False], tokens.get(True), exact)
        equal(q["matched_revision_count"], len(matches), "Missing matching revisions")
        equal([h["config_revision_id"] for h in q["hits"]], prefix, "Incomplete row hits")
        for rank, hit in enumerate(q["hits"], 1):
            rev = hit["config_revision_id"]
            equal(hit["rank"], rank, "Wrong hit position")
            equal(hit["function_id"], revisions[rev]["function_id"], "Wrong hit owner")
            require(rev in matches and hit.get("matches"), "Unsubstantiated row hit")
            equal(
                sorted(hit["matches"], key=encode),
                sorted(matches[rev], key=encode),
                "Changed match provenance",
            )
        facts = [
            assertions[x]
            for c in current
            for x in c["assertion_ids"]
            if assertions[x]["property"] in definitions
        ]
        for h in q["hits"]:
            contributions = h["contributions"]
            observations = contributions_by_revision[h["config_revision_id"]]
            equal(
                [c["assertion_id"] for c in contributions],
                [f["assertion_id"] for f in facts],
                "Missing contribution",
            )
            for item, f in zip(contributions, facts, strict=True):
                attr = f["property"]
                state, value = (
                    ("CONFLICT", None)
                    if (entity, attr) in conflicts
                    else (f["value_state"], f["value"])
                )
                candidate = revisions[h["config_revision_id"]]
                if entity in uncertain:
                    reason = "AMBIGUOUS_JOIN"
                elif owners[row] != {h["function_id"]}:
                    reason = "OUT_OF_SCOPE"
                else:
                    reason = _direction(definitions[attr], state, value, candidate, attr)
                equal(item["attribute"], attr, "Different observation")
                equal(
                    item["lineage_id"],
                    key([lineages[row], attr, state, value]),
                    "Rekeyed contribution",
                )
                equal(item["reason"], reason, "Unsubstantiated direction")
                sign = {"TYPED_MATCH": 1, "TYPED_MISMATCH": -1}.get(reason, 0)
                equal(item["sign"], sign, "Wrong contribution sign")
                observations.add((item["lineage_id"], sign))
    scores = {
        r: sum(sign for _, sign in observations)
        for r, observations in contributions_by_revision.items()
    }
    equal(trace["scores"], scores, "Wrong signed totals")
    equal(trace["raw_revision_ids"], sorted(scores), "Wrong raw revisions")
    leads = scores.keys() | exploratory
    tentative = {revisions[r]["function_id"] for r in leads} - confirmed
    equal(trace["tentative_function_ids"], sorted(tentative), "Wrong tentative owners")
    expanded = leads | {r for f in confirmed for r in CATALOG[f]}
    equal(sorted(expanded), trace["expanded_revision_ids"], "Incorrect family expansion")


def verify_observations(receipt):
    _selection(receipt)
    _checks(receipt)
    _trace(receipt, *_native(receipt))
    # First establish which blockers the native evidence requires. Otherwise
    # a missing original can look like a new rejection during retrieval.
    measurement.preparation(receipt)
    verify_decision_inventory(receipt)
    verify_validation_issues(receipt["source"])


def _planner(plan, report):
    _check_digest(report, "report_hash")
    return dict(
        plan_hash=key(plan),
        planner_only=plan["search"]["complete"]
        and plan["preference_optimal"]
        and plan["best_plan_count"] == 1
        and not any(i["severity"] == "BLOCKING" for i in plan["issues"]),
        validated=report["approval_eligible"],
        planner_codes=sorted({i["code"] for i in plan["issues"]}),
        codes=sorted({i["code"] for i in report["issues"]}),
        check_count=len(report["checks"]),
    )


def _removal(source, damaged, gap):
    original = source["report"]
    order = source["order"]
    payload = dict(source["decision"]["payload"], evidence_ids=_decision_evidence(order, damaged))
    _report_binding(gap, payload)
    for field in ("schema_version", "validator_version", "checks", "evidence_ids"):
        equal(gap[field], original[field], "Changed validation after coverage removal")
    require(gap["approval_eligible"] is False, "Approved despite missing coverage")
    code = "COVERAGE_REPLAY_MISMATCH"
    remaining = [i for i in gap["issues"] if i["code"] != code]
    scope = order["order_snapshot_id"]
    prior = original["issues"]
    # The coverage mismatch blocks the independent challenge before it starts.
    # A previously verified challenge timeout therefore belongs only to the
    # original arm. Never discard a planner limit or any other original issue.
    timeout = _identifier("SEARCH_LIMIT_REACHED", scope, "verification", [])
    if not source["plan"]["issues"] and [i["issue_id"] for i in prior] == [timeout]:
        prior = []
    equal(remaining, prior, "Changed original issues after coverage removal")
    verified = sorted({c["requirement_id"] for c in source["plan"]["coverage_claims"]})
    mismatch = [i for i in gap["issues"] if i["code"] == code]
    require(len(mismatch) == 1, "Missing or repeated coverage finding")
    expected = blocker(
        scope,
        code,
        "coverage",
        verified,
        "Claimed coverage differs from current independently verified evidence.",
    )
    equal(mismatch[0], expected, "Unbound coverage finding")


def verify_clocks(usage, normalization=None):
    """The audit runs both interpretations sequentially after the timed pipeline."""
    for name in ("input_ns", "elapsed_ns", "process_ns"):
        require(type(usage.get(name)) is int and usage[name] > 0, "Missing clock")
    measured = usage["input_ns"] + usage["elapsed_ns"]
    if normalization is not None:
        require(
            type(normalization) is dict and set(normalization) == {"with", "without"},
            "Invalid normalization arms",
        )
        for sample in normalization.values():
            require(type(sample) is dict, "Invalid normalization sample")
            elapsed = sample.get("elapsed_ns")
            require(type(elapsed) is int and elapsed > 0, "Invalid normalization clock")
            measured += elapsed
    require(measured <= usage["process_ns"], "Clock disagreement")


def inspect_audit(audit):
    require(audit.get("normalization") is not None, "Missing normalization controls")
    verify_clocks(audit["usage"], audit["normalization"])
    order = audit["source"]["order"]
    measurement.normalization(audit)
    interpretation = {}
    for arm in ("with", "without"):
        sample = audit["normalization"][arm]
        contents = sample["contents"]
        for k in ("source_documents", "source_blocks"):
            equal(contents[k], order[k], "Control changed the native input")
        control = {k: v for k, v in contents["context"].items() if k != "language_profile"}
        expected = dict(
            native=sample["native"],
            control=key(control),
            language=contents["context"].get("language_profile"),
            interpretation=key(contents),
            clauses=len(contents["clauses"]),
            unparsed=sum(c["disposition"] == "UNRESOLVED" for c in contents["clauses"]),
            requirements=len(contents["requirements"]),
            assertions=len(contents["assertions"]),
            issues=sorted({i["code"] for i in contents["issues"]}),
            elapsed_ns=sample["elapsed_ns"],
        )
        equal(sample, dict(expected, contents=contents), "Invalid interpretation measurement")
        interpretation[arm] = expected
    marginal = audit["order_check"]
    plan = audit["source"]["plan"]
    result = _planner(plan, audit["source"]["report"])
    if plan["coverage_claims"]:
        gap = marginal["removed_report"]
        damaged = dict(plan, coverage_claims=[])
        _removal(audit["source"], damaged, gap)
        result["coverage_removed"] = _planner(damaged, gap)
        equal(marginal, dict(result, removed_report=gap), "Mismatched planner or independent check")
    else:
        equal(marginal, result, "Mismatched planner control")
    return interpretation, result

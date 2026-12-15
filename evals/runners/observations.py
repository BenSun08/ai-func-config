"""Audit returned domain records as JSON. No matcher or selection code is imported."""

import re
from collections import defaultdict

from evals.runners.references import CATALOG, digest, encode

REQUIRED = "REQUIRED_CONDITION"
VERIFIERS = {"EXACT_FIELD", "APPROVED_RULE", "TRUTH_TABLE", "EVENT_TRACE", "MANUAL_REVIEW"}


def key(value):
    return "sha256:" + digest(encode(value))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def equal(left, right, reason):
    # Treat a boolean and a number as different observations.
    require(encode(left) == encode(right), reason)


def checksum(value):
    return isinstance(value, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", value)


def _check_digest(item, field):
    equal(item[field], key({k: v for k, v in item.items() if k != field}), f"Wrong {field}")


def _indexed(values, field):
    result = {v[field]: v for v in values}
    require(len(result) == len(values), f"Repeated {field}")
    return result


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
    _check_digest(report, "report_hash")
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
    equal(report["validator_version"], receipt["components"]["validator"], "Validator drift")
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
    if obs["approval_eligible"]:
        require(receipt["preparation_complete"] and obs["complete"], "Incomplete approval")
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


def _checks(receipt):
    source = receipt["source"]
    prep, report, plan = source["preparation"], source["report"], source["plan"]
    obs = receipt["observed"]
    reported = _indexed(report["checks"], "check_id")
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
    for owner, p in prep["packets"].items():
        families[owner] = sorted(p["candidates"]["search"]["searched_revision_ids"])
        for f in p["context"]["facts"]:
            found[f["fact_id"]].add(owner)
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
                for c in a["checks"]:
                    if _required(c):
                        equal(reported.get(c["check_id"]), c, "Omitted selected check")
    equal(projected, obs["checks"], "Candidate proofs disagree")
    require(selected <= projected.keys(), "Unexamined choice")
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


def _identity(order):
    representatives = {}
    for link in order["links"]:
        if link["disposition"] == "ACCEPTED":
            pair = link["source_entity_id"], link["target_entity_id"]
            for i in pair:
                representatives.setdefault(i, set()).update(pair)
    return {i: min(s) for i, s in representatives.items()}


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
        rows[c["subject_id"]].append(c)
        if loc["cells"][0].startswith("A"):
            subjects[c["subject_id"]] = addr
        for ref in c["assertion_ids"]:
            by_assertion[ref].add(addr)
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
    passes = search["passes"]
    methods = [("LEXICAL", trace["row_limit"])]
    if trace["policy"] == "hybrid" and len(passes) == 2:
        methods.append(("BROAD", 100))
    equal([(r["method"], r["limit"]) for r in passes], methods, "Incorrect query limits")
    for r in passes:
        ids = r["revision_ids"]
        require(
            len(set(ids)) == len(ids) == min(r["limit"], r["eligible_count"]), "Incomplete pass"
        )
    final = passes[-1]
    ids = final["revision_ids"]
    equal(hits, ids[: len(hits)], "Incorrect hit order")
    if len(passes) == 1:
        equal(query["matched_revision_count"], final["eligible_count"], "Wrong count")
    else:
        equal(
            final["eligible_count"], sum(map(len, CATALOG.values())), "Wrong broad search inventory"
        )
        require(
            passes[0]["eligible_count"]
            <= query["matched_revision_count"]
            <= final["eligible_count"],
            "Unbounded matched revision count",
        )
        equal(
            passes[0]["revision_ids"], ids[: len(passes[0]["revision_ids"])], "Missing first pass"
        )
    complete = len(ids) == final["eligible_count"]
    equal(search["complete"], complete, "Pass completeness")
    equal(search["budget_exhausted"], not complete, "Pass budget")
    equal(search["nodes_visited"], len(ids), "Pass visits")
    equal(search["searched_revision_ids"], sorted(ids), "Changed searched family")


def _direction(definition, state, value, candidate, attribute):
    if definition["decision_role"] == "DISPLAY_ONLY":
        return "DISPLAY_ONLY"
    if state != "KNOWN":
        return "ORDER_" + state
    cell = candidate["attributes"].get("configuration/" + attribute)
    if cell is None:
        return "CANDIDATE_MISSING"
    if cell["value_state"] != "KNOWN":
        return "CANDIDATE_" + cell["value_state"]
    if cell["review_state"] != "CONFIRMED":
        return "CANDIDATE_UNREVIEWED"
    kind = {"BOOLEAN": bool, "INTEGER": int, "DECIMAL": float, "STRING_ID": str, "ENUM": str}.get(
        definition["value_type"]
    )
    domain = definition["domain"]
    if (
        definition["comparison_operator"] != "EQ"
        or definition["unit"] is not None
        or kind is None
        or type(value) is not kind
        or type(cell["value"]) is not kind
        or domain is not None
        and (value not in domain or cell["value"] not in domain)
    ):
        return "UNSUPPORTED_COMPARISON"
    return "TYPED_MATCH" if value == cell["value"] else "TYPED_MISMATCH"


def _trace(receipt, rows, representatives, lineages):
    order = receipt["source"]["order"]
    trace = receipt["trace"]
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
        owners = {c["function_id"] or functions.get(entity) for c in current} - {None}
        facts = [
            assertions[x]
            for c in current
            for x in c["assertion_ids"]
            if assertions[x]["property"] in definitions
        ]
        for h in q["hits"]:
            contributions = h["contributions"]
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
                elif owners != {h["function_id"]}:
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
    expanded = set(trace["raw_revision_ids"])
    for owner in trace["confirmed_function_ids"]:
        expanded.update(CATALOG[owner])
    for search in trace.get("explorations", {}).values():
        expanded.update(search["searched_revision_ids"])
    equal(sorted(expanded), trace["expanded_revision_ids"], "Incorrect family expansion")


def verify_observations(receipt):
    _selection(receipt)
    _checks(receipt)
    _trace(receipt, *_native(receipt))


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


def inspect_audit(audit):
    order = audit["source"]["order"]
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
        result["coverage_removed"] = _planner(dict(plan, coverage_claims=[]), gap)
        equal(marginal, dict(result, removed_report=gap), "Mismatched planner or independent check")
    else:
        equal(marginal, result, "Mismatched planner control")
    return interpretation, result

"""Check the workbook evidence behind retrieval before measuring engineering results."""

from evals.runners.records import _indexed, equal, require


def direction(definition, state, value, candidate, attribute):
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


def _supported(context):
    # The native ledger audit checks each excerpt and its assertions, including
    # their values, scope and representative. A missing assertion cannot vote.
    claims = _indexed(context.get("assertions", []), "assertion_id")
    for item in context.get("excerpts", []):
        c = item["clause"]
        refs = c["assertion_ids"]
        require(set(refs) <= claims.keys(), "Missing or foreign candidate evidence")
        if (
            item["role"] == "SUPPORT"
            and c["statement_scope"] == "CURRENT_ORDER"
            and c["disposition"] == "PARSED"
            and all(claims[r]["value_state"] == "KNOWN" for r in refs)
        ):
            yield from refs


def _mismatches(context, candidate, fields, supported, subjects):
    # Local engineering conditions and open comparisons are not hard
    # exclusions, even if a later independent check failed on the same field.
    engineering = {s["attribute_code"] for s in candidate.get("conditions", [])}
    for fact in context.get("facts", []):
        prop, subject = fact["property"], fact["subject_id"]
        if prop not in fields or prop in engineering or subject not in subjects:
            continue
        refs = set(fact["assertion_ids"])
        if not refs & supported:
            continue
        reason = direction(fields[prop], fact["value_state"], fact["value"], candidate, prop)
        if reason != "TYPED_MISMATCH":
            continue
        cell = candidate["attributes"]["configuration/" + prop]
        citations = set(cell["evidence_ids"])
        if citations and citations <= set(candidate["source_block_ids"]):
            failure = dict(
                comparator="typed-exact-v1",
                target=prop,
                outcome="FAIL",
                candidate_value=cell["value"],
                order_value=fact["value"],
                evidence_ids=sorted(refs | citations),
            )
            yield subject, failure


def _open(candidate, fields, facts, subjects, ambiguous, limits):
    for prop in sorted(fields):
        for subject in subjects or [None]:
            entry = dict(config_revision_id=candidate["config_revision_id"], attribute=prop)
            reasons = limits.copy()
            if subject is not None:
                entry["instance_id"] = subject
            if subject in ambiguous:
                reasons.add("AMBIGUOUS_JOIN")
            if "configuration/" + prop not in candidate["attributes"]:
                reasons.add("CANDIDATE_MISSING")
            fact = facts.get((subject, prop))
            if not fact:
                reasons.add("ORDER_MISSING")
            else:
                status = direction(
                    fields[prop], fact["value_state"], fact["value"], candidate, prop
                )
                if status not in {"TYPED_MATCH", "TYPED_MISMATCH"}:
                    reasons.add(status)
            for reason in sorted(reasons):
                yield dict(entry, reason=reason)


def verify_candidates(packet, family, knowledge):
    """Partition each family once. Fixed replay can limit checks, never rewrite this partition."""
    context = packet["context"]
    options = packet["candidates"]
    definitions = knowledge["contents"]["attributes"]["definitions"]
    fields = {
        d["attribute_code"]: d
        for d in definitions
        if d["decision_role"] == "REQUIRED_CONDITION"
        and any("configuration/" + d["attribute_code"] in c["attributes"] for c in family.values())
    }
    inst = [
        i["instance_id"]
        for i in context.get("instances", [])
        if i["function_id"] == context["function_id"]
    ]
    facts = {(f["subject_id"], f["property"]): f for f in context.get("facts", [])}
    issues = context.get("issues", [])
    limits = {i["code"] for i in issues} & {"LINK_SCOPE_LIMIT", "PARSE_INCOMPLETE"}
    ambiguous = {i["resolution_target"] for i in issues if i["code"] == "AMBIGUOUS_JOIN"}
    disputed = {i["resolution_target"] for i in issues if i["code"] == "SOURCE_CONFLICT"}
    weak = {
        link[k]
        for link in context.get("links", [])
        if link["disposition"] == "UNCERTAIN"
        for k in ("source_entity_id", "target_entity_id")
    }
    supported = set() if limits else set(_supported(context))
    eligible = set(inst) - weak - disputed - ambiguous
    kept, excluded, pending = [], [], []
    mismatches = []
    for revision in sorted(family):
        candidate = family[revision]
        failures = list(_mismatches(context, candidate, fields, supported, eligible))
        if failures:
            excluded.append(dict(candidate=candidate, comparisons=[f for _, f in failures]))
            mismatches.extend((revision, subject, f) for subject, f in failures)
        else:
            kept.append(candidate)
            pending.extend(_open(candidate, fields, facts, inst, ambiguous, limits))
    equal(options.get("exclusions", []), excluded, "Unverified workbook exclusion")
    equal(options["candidates"], kept, "Changed candidate partition")
    equal(options.get("open_comparisons", []), pending, "Wrong open comparisons")
    equal(options["outcome"], "KNOWN_FAMILY" if kept else "NO_MATCH_FOUND", "Wrong family result")
    return mismatches

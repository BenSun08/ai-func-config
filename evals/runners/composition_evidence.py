"""Scope and refusal evidence for the single reviewed Mica joint template.

Read only acquisition records. The native checks separately verify the
clauses, link endpoints, roots and projected current facts. Never infer why
a request failed from the presence or absence of a participant packet.
"""

from collections import Counter

from evals.runners.records import _indexed, require

_EXCLUDED = "Excluded composition participant"


def representatives(order):
    groups = {}
    for link in order["links"]:
        if link["disposition"] == "ACCEPTED":
            pair = link["source_entity_id"], link["target_entity_id"]
            for i in pair:
                groups.setdefault(i, set()).update(pair)
    return {i: min(s) for i, s in groups.items()}


def _interface(order, req, representatives):
    refs = set(req["source_assertion_ids"])
    spec = req["composition"]
    if field := spec.get("interface_property"):
        subject = representatives.get(req["scope"], req["scope"])
        wires = [
            f
            for f in order["facts"]
            if (f["subject_id"], f["property"]) == (subject, field)
            and f["value_state"] == "KNOWN"
            and f["value"] == spec["interface_assumptions"]
            and f["assertion_ids"]
        ]
        if len(wires) != 1:
            return None
        refs.update(wires[0]["assertion_ids"])
    return sorted(refs)


def _scope(order, req, template, counts, owners, states, refs, excluded):
    spec = req["composition"]
    if counts[spec["pattern"]] != 1:
        return "Missing unique order scope or selected participant"
    relevant = {
        req["requirement_id"],
        req["scope"],
        *req["source_assertion_ids"],
        *template["participants"],
    }
    if any(
        i["severity"] == "BLOCKING"
        and (
            i["code"] in {"PARSE_INCOMPLETE", "LINK_SCOPE_LIMIT"}
            or i["resolution_target"] in relevant
            or relevant.intersection(i["evidence_ids"])
        )
        for i in order["issues"]
    ):
        return "Unresolved evidence in the composition scope"
    if excluded:
        return _EXCLUDED
    owner = owners.get(req["scope"])
    if owner not in template["participants"] or states[owner]["demand_state"] != "REQUIRED":
        return "Request is not assigned to a required participant"
    if refs is None:
        return "Missing current interface evidence"
    if sorted(spec["clauses"]) != sorted(template["required_clauses"]):
        return "Unallocated or unmatched composition clause"
    if any(spec[k] != template[k] for k in ("interface_assumptions", "operating_domain")):
        return "Unverified operating domain or interface assumptions"
    return None


def inventory(source):
    order = source["order"]
    requests = [r for r in order["requirements"] if r.get("composition")]
    if not requests:
        return [], []
    counts = Counter(r["composition"]["pattern"] for r in requests)
    templates = _indexed(source["knowledge"]["contents"]["compositions"], "template_revision_id")
    states = _indexed(order["root_demands"], "function_id")
    proof = _indexed(order.get("demand_evidence", []), "function_id")
    evidence = {f: item["evidence_ids"] for f, item in proof.items()}
    canonical = representatives(order)
    owners = {i["instance_id"]: i.get("function_id") for i in order["instances"]}
    owners.update({k: owners.get(v) for k, v in canonical.items()})
    accepted, rejected = [], []
    for req in requests:
        rid = req["requirement_id"]
        pattern = req["composition"]["pattern"]
        matches = [t for t in templates.values() if t["requirement_pattern"] == pattern]
        citations = set(req["source_assertion_ids"])
        if len(matches) != 1:
            rejected.append(
                (
                    "UNSUPPORTED_COMPOSITION",
                    rid,
                    citations,
                    "Missing or ambiguous released composition",
                )
            )
            continue
        [template] = matches
        require(
            template["review_state"] == "CONFIRMED"
            and template["trace"]
            and template["verification_method"] == "EVENT_TRACE",
            "Unreleased allocation",
        )
        participants = set(template["participants"])
        pending = {
            f
            for f in participants
            if "link_policy" in order["context"]
            and states[f]["demand_state"] == "UNDETERMINED"
            and states[f]["resolution"] == "NEEDS_EVIDENCE"
            and evidence.get(f)
        }
        if pending:
            for owner in sorted(pending):
                rejected.append(
                    (
                        "DEPENDENCY_CONFLICT",
                        owner,
                        {rid, template["template_revision_id"], *citations, *evidence[owner]},
                        "Resolve the negative claim against this required participant.",
                    )
                )
            continue
        excluded = {f for f in participants if states[f]["demand_state"] == "NOT_REQUIRED"}
        refs = _interface(order, req, canonical)
        reason = _scope(order, req, template, counts, owners, states, refs, excluded)
        if reason:
            if reason == _EXCLUDED:
                citations.update(ref for f in excluded for ref in evidence[f])
            rejected.append(("UNSUPPORTED_COMPOSITION", rid, citations, reason))
        else:
            accepted.append((req, template, refs))
    return accepted, rejected

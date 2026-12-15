"""Independent inventory of checks for the registered Mica requirement forms.

Use the captured clauses, released templates and definition citations. A
local pass only witnesses one participant. The report has a separate
connected trace and a separate coverage claim for each participant.
"""

from collections import defaultdict
from dataclasses import dataclass

from evals.runners.records import _identifier, _indexed, equal, key, require
from evals.runners.references import encode


@dataclass(frozen=True)
class Assignment:
    request: str
    template: dict
    fields: dict
    evidence: set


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
        ]
        if len(wires) != 1:
            return None
        refs.update(wires[0]["assertion_ids"])
    return sorted(refs)


def assignments(source, representatives):
    order = source["order"]
    prep = source["preparation"]
    templates = _indexed(source["knowledge"]["contents"]["compositions"], "template_revision_id")
    expected = {}
    for req in order["requirements"]:
        if not (spec := req.get("composition")):
            continue
        rid = req["requirement_id"]
        matches = [t for t in templates.values() if t["requirement_pattern"] == spec["pattern"]]
        refs = _interface(order, req, representatives)
        if len(matches) != 1 or refs is None:
            require(
                any(
                    i["code"] == "UNSUPPORTED_COMPOSITION" and i["resolution_target"] == rid
                    for i in prep["issues"]
                ),
                "Missing interface or composition rejection",
            )
            continue
        [template] = matches
        ref = template["template_revision_id"]
        require(
            template["review_state"] == "CONFIRMED" and template["trace"], "Unreleased allocation"
        )
        for name in ("interface_assumptions", "operating_domain"):
            equal(spec[name], template[name], "Different composition scope")
        equal(
            sorted(spec["clauses"]), sorted(template["required_clauses"]), "Missing template clause"
        )
        for owner in template["participants"]:
            require(
                owner not in expected and owner in prep["packets"],
                "Missing or ambiguous allocation",
            )
            fields, obligations = {}, []
            for part in template["obligations"]:
                if part["function_id"] != owner:
                    continue
                for field, value in part.get("required_fields", {}).items():
                    equal(fields.setdefault(field, value), value, "Conflicting allocation")
                obligations.append(
                    dict(
                        clause_id=part["clause_id"],
                        function_id=owner,
                        source_assertion_ids=refs,
                        requirement_id=rid,
                        template_revision_id=ref,
                        contribution_role=part["role"],
                    )
                )
            packet = prep["packets"][owner]
            require(obligations, "No work assigned to participant")
            equal(packet["obligations"], obligations, "Wrong allocated obligations")
            equal(packet["context"]["allocation_hash"], key(obligations), "Unbound allocation")
            expected[owner] = Assignment(rid, template, fields, {ref, *refs})
    for owner, packet in prep["packets"].items():
        if owner not in expected:
            equal(
                [packet["obligations"], packet["context"].get("allocation_hash")],
                [[], None],
                "Unexpected allocation",
            )
    return expected


def _participant(assignment, definition):
    """Register the limited direct Boolean ports and confirmed fields in this catalog."""
    owner = definition["function_id"]
    template = assignment.template
    refs = set(assignment.evidence)
    behavior = definition.get("formal_behavior")
    if not behavior:
        return "UNKNOWN", "Unsupported or unbound participant behavior", refs
    native = set(definition["source_block_ids"]) | set(definition.get("parent_block_ids", []))
    require(
        behavior["mode"] == "EXACT_WITHIN_DOMAIN"
        and not behavior["unsupported"]
        and bool(behavior["evidence_ids"])
        and set(behavior["evidence_ids"]) <= native,
        "Unsupported participant definition",
    )
    for field, value in assignment.fields.items():
        attr = definition["attributes"].get("configuration/" + field)
        if not attr or attr["value_state"] != "KNOWN" or attr["review_state"] != "CONFIRMED":
            return "UNKNOWN", "Unverified allocated field " + field, refs
        require(
            attr["evidence_ids"] and set(attr["evidence_ids"]) <= native,
            "Unverified allocation citation",
        )
        equal(attr["value"], value, "Nonmatching allocated value")
    tasks = [t for t in template["obligations"] if t["function_id"] == owner]
    drivers = _indexed(behavior["rules"], "output")
    required = {name for task in tasks for name in task["outputs"]}
    equal(sorted(drivers), sorted(required), "Unsupported output inventory")
    for task in tasks:
        used = set()
        for output in task["outputs"]:
            rule = drivers[output]
            require(
                rule["trigger"] == "RISING" and rule["tolerance_ms"] == 0,
                "Unsupported participant timing",
            )
            for edge in (rule["condition"], rule.get("reset")):
                if edge:
                    require(
                        edge["operator"] == "EQ" and type(edge["value"]) is bool,
                        "Unsupported participant input",
                    )
                    used.add(edge["signal"])
        require(set(task["inputs"]) <= used, "Unused allocated input")
    refs.update(behavior["evidence_ids"])
    for link in template["connections"]:
        if owner == link["producer"]:
            direction, name = "OUT", link["output"]
        elif owner == link["consumer"]:
            direction, name = "IN", link["input"]
        else:
            continue
        ports = [p for p in definition["ports"] if (p["direction"], p["name"]) == (direction, name)]
        require(
            len(ports) == 1
            and ports[0]["evidence_ids"]
            and set(ports[0]["evidence_ids"]) <= native,
            "Unsupported local port",
        )
        for prop in ("signal_identity", "polarity_or_encoding", "timing", "reset"):
            equal(ports[0][prop], link[prop], "Different local interface")
        refs.update(ports[0]["evidence_ids"])
    return "PASS", "LOCAL_ALLOCATION", refs


def _local_record(version, definition, assignment):
    rev = definition["config_revision_id"]
    req = assignment.request
    template = assignment.template["template_revision_id"]
    result, reason, refs = _participant(assignment, definition)
    return dict(
        check_id=_identifier("CHECK", version, template, rev, req),
        config_revision_id=rev,
        requirement_ids=[req],
        method="APPROVED_RULE",
        outcome=result,
        comparator=version + "/participant",
        evidence_ids=sorted(refs),
        applicable=True,
        counterexample=None,
        reason=reason,
        verification_scope="Local obligations only. Joint behavior must be checked separately.",
    )


def _manual(version, definition, req, target, reason):
    rev = definition["config_revision_id"]
    refs = set(definition["source_block_ids"])
    refs.update(req["source_assertion_ids"])
    return dict(
        check_id=_identifier("CHECK", version, rev, target, None),
        config_revision_id=rev,
        requirement_ids=[req["requirement_id"]],
        applicable=None,
        counterexample=None,
        method="MANUAL_REVIEW",
        outcome="UNKNOWN",
        comparator=version,
        reason=reason,
        evidence_ids=sorted(refs),
        operands=dict(
            target=target, order_value=req["action"], candidate_value=definition["behavior"]
        ),
    )


def verify(
    components,
    context,
    definition,
    assignment,
    support,
    scopes,
    specs,
    targets,
    checks,
    representatives,
):
    """Account for each requirement on each checked revision, even outside the winning plan."""
    linked = defaultdict(set)
    other = []
    version = components["candidate"]
    if assignment:
        other.append(_local_record(components["composition"], definition, assignment))
        for field in assignment.fields:
            for subject in scopes:
                linked[subject, field].add(assignment.request)
    for req in context["requirements"]:
        rid = req["requirement_id"]
        if not set(req["source_assertion_ids"]) <= support:
            other.append(_manual(version, definition, req, rid, "REQUIREMENT_REPLAY_MISMATCH"))
            continue
        if req.get("composition") and (not assignment or assignment.request != rid):
            other.append(_manual(version, definition, req, rid, "UNVERIFIED_BEHAVIOR"))
            continue
        require(
            req["extraction_status"] == "CONFIRMED" and not req.get("behavior"),
            "Unsupported requirement form in measured catalog",
        )
        subject = representatives.get(req["scope"], req["scope"])
        if req.get("property_keys"):
            if subject not in scopes:
                other.append(_manual(version, definition, req, rid, "UNRESOLVED_DEVICE"))
                continue
            for field in req["property_keys"]:
                # An explicit field still needs a comparison when the
                # attribute control removes its reviewed definition.
                if field not in targets or (
                    field in specs and specs[field]["decision_role"] != "REQUIRED_CONDITION"
                ):
                    other.append(
                        _manual(
                            version, definition, req, rid + "/" + field, "UNCHECKED_REQUIREMENT"
                        )
                    )
                else:
                    linked[subject, field].add(rid)
        else:
            equal(req["action"], "Require " + definition["function_id"], "Unknown requirement")
    extras = []
    for check in checks.values():
        if check.get("method") == "EXACT_FIELD":
            scope = check.get("instance_id"), check["operands"]["target"]
            equal(
                check["requirement_ids"],
                sorted(linked.pop(scope, set())),
                "Wrong requirement assignment",
            )
        else:
            extras.append(check)
    require(not linked, "Missing required local field")
    equal(
        sorted(extras, key=encode), sorted(other, key=encode), "Missing or unsupported local proof"
    )

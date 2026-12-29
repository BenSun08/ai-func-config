"""Read-only projections of native validation issues and traceable review targets."""

from collections import defaultdict

from busconfig.review.clarifications import correctable_facts


def spans(order):
    return {a.assertion_id: a.source_block_ids for a in order.assertions}


def targets(draft):
    order = draft.order
    assertions = spans(order)
    for function, packet in sorted(draft.preparation.packets.items()):
        allowed = correctable_facts(order, packet, order.instances)
        for fact in packet.context.facts:
            if fact.fact_id not in allowed:
                continue
            yield fact.model_dump(mode="json") | {
                "function": function,
                "property": allowed[fact.fact_id],
                "blocks": sorted({b for a in fact.assertion_ids for b in assertions.get(a, ())}),
            }


def rank(issue):
    code = issue.code
    if issue.severity != "BLOCKING":
        return 3
    if any(k in code for k in ("CONFLICT", "EXCLUSION", "VIOLATION", "FORBIDDEN", "INELIGIBLE")):
        return 0
    if code in {"INCOMPLETE_SELECTION", "MISSING_REQUIRED_SELECTION", "UNCOVERED_REQUIREMENT"}:
        return 2
    return 1


def issues(draft):
    order = draft.order
    sources = spans(order)
    owners = defaultdict(set)
    blocks = {b.block_id for b in order.source_blocks}
    instances = {i.instance_id: i.function_id for i in order.instances}
    for fact in order.facts:
        if owner := instances.get(fact.subject_id):
            for ref in (fact.fact_id, fact.subject_id, *fact.assertion_ids):
                owners[ref].add(owner)
        sources[fact.fact_id] = tuple(b for a in fact.assertion_ids for b in sources.get(a, ()))
    for requirement in order.requirements:
        sources[requirement.requirement_id] = tuple(
            b for a in requirement.source_assertion_ids for b in sources.get(a, ())
        )
    for demand in order.demand_evidence:
        for ref in demand.evidence_ids:
            owners[ref].add(demand.function_id)

    alternatives = {}
    for function, packet in draft.preparation.packets.items():
        owners[function].add(function)
        alternatives[function] = []
        for assessment in packet.assessments:
            key = assessment.config_revision_id
            owners[key].add(function)
            alternatives[function].append(key)
            for check in assessment.checks:
                owners[check.check_id].add(function)
                for ref in (*check.evidence_ids, *check.requirement_ids):
                    owners[ref].add(function)
    for ref, ids in sources.items():
        for b in ids:
            owners[b].update(owners[ref])

    result = []
    for issue in draft.validation.issues:
        refs = {issue.resolution_target, issue.scope, *issue.evidence_ids}
        refs.update(b for ref in list(refs) for b in sources.get(ref, ()))
        affected = {owner for ref in refs for owner in owners.get(ref, ())}
        # A dependency affects both the parent choice and the required target.
        edges = draft.plan.dependency_edges
        while True:
            paths = [e for e in edges if affected & {e.source_function_id, e.target_function_id}]
            related = {k for e in paths for k in (e.source_function_id, e.target_function_id)}
            if related <= affected:
                break
            affected.update(related)
        result.append(
            issue.model_dump(mode="json")
            | {
                "rank": rank(issue),
                "affected": sorted(affected),
                "alternatives": sorted({c for f in affected for c in alternatives.get(f, ())}),
                "blocks": sorted(refs & blocks),
                "paths": [edge.model_dump(mode="json") for edge in paths],
            }
        )
    return sorted(result, key=lambda x: (x["rank"], -len(x["alternatives"]), x["issue_id"]))
